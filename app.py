import streamlit as st
import pandas as pd
import random
import os
from openai import OpenAI

from src.simulation import simulate_campaign
from src.experiment import run_experiments
from src.insights import generate_strategy_insights, UPLIFT_THRESHOLD

st.set_page_config(page_title="User Lifecycle Growth System", layout="wide")

# ─────────────────────────────────────────────────────────
# 1. Mock Dataset
# ─────────────────────────────────────────────────────────

random.seed(42)
USER_TYPES = ["beginner", "active_trader", "passive_investor"]

def generate_users(n=50):
    users = []
    for i in range(1, n + 1):
        days = random.randint(0, 180)
        has_funded = random.random() > 0.3
        last_trade = random.randint(0, 30) if has_funded else None
        total_trades = random.randint(0, 200) if has_funded else 0
        tickets = random.randint(0, 5)
        resp_time = round(random.uniform(1.0, 48.0), 1)
        utype = random.choice(USER_TYPES)
        users.append({
            "user_id": f"U{i:04d}",
            "days_since_signup": days,
            "has_funded": has_funded,
            "last_trade_days": last_trade,
            "total_trades": total_trades,
            "support_tickets_last_30d": tickets,
            "avg_response_time": resp_time,
            "user_type": utype,
        })
    return pd.DataFrame(users)

# ─────────────────────────────────────────────────────────
# 2. Lifecycle Stage Assignment
# ─────────────────────────────────────────────────────────

def assign_stage(row):
    if row["days_since_signup"] <= 1:
        return "acquisition"
    if not row["has_funded"] or row["total_trades"] == 0:
        return "onboarding"
    last = row["last_trade_days"]
    trades = row["total_trades"]
    if trades == 1 and last is not None and last <= 7:
        return "activation"
    if last is not None and last > 7 and trades > 1:
        return "inactive"
    if last is not None and last > 14 and trades >= 1:
        return "win_back"
    if trades >= 10 and last is not None and last <= 7:
        return "retention"
    if trades >= 1 and last is not None and last <= 7:
        return "engagement"
    return "onboarding"

# ─────────────────────────────────────────────────────────
# 5. Pain Point Map
# ─────────────────────────────────────────────────────────

PAIN_POINTS = {
    ("acquisition",       "beginner"):          "Uncertainty about how to get started",
    ("acquisition",       "active_trader"):     "Evaluating platform vs competitors",
    ("acquisition",       "passive_investor"):  "Unclear long-term value proposition",
    ("onboarding",        "beginner"):          "Confusion and fear of making first trade",
    ("onboarding",        "active_trader"):     "Friction in account setup / funding",
    ("onboarding",        "passive_investor"):  "Not sure which products to explore",
    ("activation",        "beginner"):          "Low confidence after first trade",
    ("activation",        "active_trader"):     "Needs faster execution tools",
    ("activation",        "passive_investor"):  "Unsure about recurring investment options",
    ("engagement",        "beginner"):          "Needs education to trade consistently",
    ("engagement",        "active_trader"):     "Wants real-time data and advanced charts",
    ("engagement",        "passive_investor"):  "Portfolio tracking feels passive",
    ("retention",         "beginner"):          "Risk of overtrading without knowledge",
    ("retention",         "active_trader"):     "Seeking competitive edge and analytics",
    ("retention",         "passive_investor"):  "Needs performance benchmarking",
    ("inactive",          "beginner"):          "Lost interest or intimidated by losses",
    ("inactive",          "active_trader"):     "Moved to a competitor platform",
    ("inactive",          "passive_investor"):  "Low motivation, set-and-forget mindset",
    ("win_back",          "beginner"):          "Forgot the platform or disengaged",
    ("win_back",          "active_trader"):     "Actively using another platform",
    ("win_back",          "passive_investor"):  "Needs a compelling reason to return",
}

def get_pain_point(stage, utype):
    return PAIN_POINTS.get((stage, utype), "Unidentified friction point")

# ─────────────────────────────────────────────────────────
# 6. Decision Engine
# ─────────────────────────────────────────────────────────

DECISIONS = {
    ("acquisition",       "beginner"):          ("Send welcome + how-to guide",          "email",  "education"),
    ("acquisition",       "active_trader"):     ("Highlight pro features",               "email",  "education"),
    ("acquisition",       "passive_investor"):  ("Share ETF / portfolio overview",       "email",  "education"),
    ("onboarding",        "beginner"):          ("Step-by-step first trade walkthrough", "in-app", "education"),
    ("onboarding",        "active_trader"):     ("Fast-track account verification",      "in-app", "education"),
    ("onboarding",        "passive_investor"):  ("Suggest auto-invest options",          "email",  "education"),
    ("activation",        "beginner"):          ("Celebrate first trade + tips",         "in-app", "education"),
    ("activation",        "active_trader"):     ("Unlock advanced order types",          "push",   "alert"),
    ("activation",        "passive_investor"):  ("Introduce dividend tracking",          "email",  "education"),
    ("engagement",        "beginner"):          ("Weekly market basics newsletter",      "email",  "education"),
    ("engagement",        "active_trader"):     ("Real-time watchlist alert",            "push",   "alert"),
    ("engagement",        "passive_investor"):  ("Monthly portfolio summary",            "email",  "retention"),
    ("retention",         "beginner"):          ("Risk management mini-course",          "in-app", "education"),
    ("retention",         "active_trader"):     ("Share trading analytics report",       "email",  "retention"),
    ("retention",         "passive_investor"):  ("Compare returns vs benchmarks",        "email",  "retention"),
    ("inactive",          "beginner"):          ("Re-engagement tip + low-risk idea",   "push",   "retention"),
    ("inactive",          "active_trader"):     ("Market movement alert",               "push",   "alert"),
    ("inactive",          "passive_investor"):  ("Portfolio drift nudge",               "email",  "retention"),
    ("win_back",          "beginner"):          ("Incentive offer + friendly reminder", "email",  "retention"),
    ("win_back",          "active_trader"):     ("New feature spotlight",               "push",   "alert"),
    ("win_back",          "passive_investor"):  ("Personalized re-engagement email",    "email",  "retention"),
}

def get_decision(stage, utype):
    return DECISIONS.get((stage, utype), ("General outreach", "email", "retention"))

# ─────────────────────────────────────────────────────────
# 3. Behavioral Signal Layer
# ─────────────────────────────────────────────────────────

def get_behavioral_signal(row, stage):
    """
    Returns a dict with:
      signal      — machine-readable label for the primary behavioral event
      trigger     — human-readable, time-aware description of what fired this
      raw_signals — list of observable fact strings shown in the UI
    """
    trades  = int(row["total_trades"])
    days    = int(row["days_since_signup"])
    funded  = row["has_funded"]
    last_t  = row["last_trade_days"]
    lt_str  = f"{int(last_t)}d ago" if pd.notna(last_t) else "never"
    tix     = int(row["support_tickets_last_30d"])

    if stage == "acquisition":
        return {
            "signal":      "new_signup",
            "trigger":     f"Account created {days}d ago — no downstream actions recorded yet",
            "raw_signals": [
                f"Days since signup: {days}",
                f"Account funded: {'Yes' if funded else 'No'}",
                f"Total trades: {trades}",
            ],
        }
    if stage == "onboarding":
        if not funded:
            sig  = "unfunded_account"
            trig = f"Account created {days}d ago — no funding event detected"
        elif days <= 3:
            # Signed up very recently, funded, but exploring without trading —
            # consistent with paper-trading or product evaluation behaviour.
            sig  = "paper_trade_only"
            trig = f"Funded {days}d ago — active but 0 real trades; likely in simulation/explore mode"
        else:
            sig  = "funded_no_trade"
            trig = f"Funded {days}d ago — 0 trades executed despite sufficient time"
        return {
            "signal":      sig,
            "trigger":     trig,
            "raw_signals": [
                f"Days since signup: {days}",
                f"Account funded: {'Yes' if funded else 'No'}",
                f"Total trades: {trades}",
                "Last trade: never",
            ],
        }
    if stage in ("activation", "engagement"):
        if trades == 1:
            sig  = "single_trade_user"
            trig = f"Only 1 trade on record ({lt_str}) — repeat trading behaviour not yet established"
        elif trades <= 9:
            sig  = "low_frequency_trader"
            trig = f"{trades} trades total, last activity {lt_str} — building a trading pattern"
        else:
            sig  = "high_frequency_trader"
            trig = f"{trades} trades total, last activity {lt_str} — consistent high-frequency rhythm"
        return {
            "signal":      sig,
            "trigger":     trig,
            "raw_signals": [
                f"Total trades: {trades}",
                f"Last trade: {lt_str}",
                f"Days since signup: {days}",
            ],
        }
    if stage == "retention":
        return {
            "signal":      "high_frequency_trader",
            "trigger":     f"Power user — {trades} lifetime trades, last activity {lt_str}",
            "raw_signals": [
                f"Total trades: {trades}",
                f"Last trade: {lt_str}",
                f"Days since signup: {days}",
                f"Support tickets (30d): {tix}",
            ],
        }
    if stage in ("inactive", "win_back"):
        days_silent = int(last_t) if pd.notna(last_t) else 0
        if days_silent > 30:
            sig  = "no_trade_30d"
            trig = f"No trading activity for {days_silent} days — past the 30-day churn threshold"
        elif trades > 0 and days_silent > 14:
            sig  = "recent_loss_dropoff"
            trig = f"Previously active ({trades} trades) — went silent {days_silent} days ago; likely post-loss dropout"
        elif stage == "win_back":
            sig  = "lapsed_user"
            trig = f"Previously active ({trades} lifetime trades) — silent for {days_silent}+ days"
        else:
            sig  = "gone_quiet"
            trig = f"No trading activity for {days_silent}+ days — elevated churn risk"
        raw = [
            f"Days since last trade: {lt_str}",
            f"Lifetime trades: {trades}",
            f"Days since signup: {days}",
            f"Support tickets (30d): {tix}",
        ]
        return {"signal": sig, "trigger": trig, "raw_signals": raw}
    return {"signal": "unknown", "trigger": "Insufficient behavioral data", "raw_signals": []}

# ─────────────────────────────────────────────────────────
# 4. Diagnosis Confidence Layer
# ─────────────────────────────────────────────────────────

DIAGNOSES = {
    ("acquisition", "beginner"): {
        "confidence": "Low",
        "reasoning": [
            "Signed up < 24h ago — no behavioral signal to confirm intent or interest level",
            "~40% of new beginners drop off before completing account funding",
            "First session experience is the primary churn driver at this stage",
        ],
    },
    ("acquisition", "active_trader"): {
        "confidence": "Medium",
        "reasoning": [
            "User profile indicates prior trading experience on another platform",
            "Likely evaluating execution speed, order types, and fee structure vs. current broker",
            "No funding yet — conversion depends on a clear differentiator surfaced quickly",
        ],
    },
    ("acquisition", "passive_investor"): {
        "confidence": "Low",
        "reasoning": [
            "No in-app actions yet — investment style inferred from signup data only",
            "Passive investors require a long-term value narrative before committing funds",
            "Silent churn risk is high without a structured onboarding nudge within 48h",
        ],
    },
    ("onboarding", "beginner"): {
        "confidence": "High",
        "reasoning": [
            "Funded or registered but 0 trades — a well-documented drop-off point in this cohort",
            "Behavioral pattern matches 'first trade hesitation' seen across similar segments",
            "Without an intervention within 3 days of funding, churn probability rises sharply",
        ],
    },
    ("onboarding", "active_trader"): {
        "confidence": "High",
        "reasoning": [
            "Experienced trader still stuck in onboarding — friction in setup or funding flow",
            "Active traders have low tolerance for friction; each hour without a trade is a risk signal",
            "Likely already trading on another platform — speed-to-first-trade is critical",
        ],
    },
    ("onboarding", "passive_investor"): {
        "confidence": "Medium",
        "reasoning": [
            "No trades executed — consistent with a passive approach, but also a conversion risk",
            "User may be exploring portfolio and product options before committing capital",
            "Needs clarity on ETF, auto-invest, or dividend portfolio options to move forward",
        ],
    },
    ("activation", "beginner"): {
        "confidence": "Medium",
        "reasoning": [
            "First trade completed — a positive intent signal, but a single data point is fragile",
            "Beginners often experience post-trade anxiety or confusion after their first execution",
            "The 48h window after first trade determines whether a repeat trading pattern forms",
        ],
    },
    ("activation", "active_trader"): {
        "confidence": "High",
        "reasoning": [
            "Only 1 trade logged — well below the expected velocity for this user type",
            "Active traders typically run multiple orders in the first session to test execution quality",
            "Likely evaluating order fills, latency, and charting depth before committing full volume",
        ],
    },
    ("activation", "passive_investor"): {
        "confidence": "Medium",
        "reasoning": [
            "First trade placed — user has crossed the intent threshold, which is the hard part",
            "Passive investors move slowly by design; this pace is expected for this profile",
            "Key risk: inactivity following first trade without a visible next step or portfolio view",
        ],
    },
    ("engagement", "beginner"): {
        "confidence": "Medium",
        "reasoning": [
            "Actively trading but knowledge gaps may compound into poor outcomes and eventual churn",
            "Beginners in this stage are vulnerable to market losses causing rapid disengagement",
            "Educational content at this point has the highest long-term retention impact",
        ],
    },
    ("engagement", "active_trader"): {
        "confidence": "High",
        "reasoning": [
            "High-frequency behavior confirmed — user is in an established trading rhythm",
            "Pain point is competitive: they need real-time data, fast alerts, and execution quality",
            "Churn risk comes from platform capability gaps, not disengagement",
        ],
    },
    ("engagement", "passive_investor"): {
        "confidence": "Medium",
        "reasoning": [
            "Occasional trades logged — consistent with a deliberate, low-frequency investment strategy",
            "User is engaged but not integrated into the platform's active features or alerts",
            "Portfolio performance visibility is the primary retention lever for this profile",
        ],
    },
    ("retention", "beginner"): {
        "confidence": "Medium",
        "reasoning": [
            "High trade volume for a beginner — likely overtrading without a defined strategy",
            "A significant loss event at this stage can trigger sudden, permanent churn",
            "Risk management education is protective: it reduces churn risk and improves LTV",
        ],
    },
    ("retention", "active_trader"): {
        "confidence": "High",
        "reasoning": [
            "Power user profile confirmed — high volume, high recency, strong platform dependency",
            "This user has outgrown basic features and needs advanced tools to stay",
            "Churn risk is low today but grows rapidly if analytics, screeners, or API access are absent",
        ],
    },
    ("retention", "passive_investor"): {
        "confidence": "High",
        "reasoning": [
            "Long-term, low-frequency user with consistent platform engagement over time",
            "Portfolio benchmark performance data is the core value driver for this profile",
            "Gradual drift to a competing platform with better reporting is the primary churn vector",
        ],
    },
    ("inactive", "beginner"): {
        "confidence": "High",
        "reasoning": [
            "Trading stopped after initial activity — pattern matches post-loss disengagement",
            "Beginners silent for 7+ days have a >60% churn rate without a direct intervention",
            "Re-engagement requires reassurance and a low-risk entry point, not a promotional push",
        ],
    },
    ("inactive", "active_trader"): {
        "confidence": "High",
        "reasoning": [
            "Active trader going silent is a strong competitive churn signal — likely on another platform",
            "Every day without contact increases the re-acquisition cost and reduces win-back probability",
            "Market-triggered outreach (volatility spike, sector move) is the highest-converting hook",
        ],
    },
    ("inactive", "passive_investor"): {
        "confidence": "Medium",
        "reasoning": [
            "Inactivity may be intentional — passive investors don't need to trade to feel engaged",
            "Risk is low engagement compounding into account closure or transfer-out",
            "Portfolio drift or benchmark underperformance notification is the most relevant trigger",
        ],
    },
    ("win_back", "beginner"): {
        "confidence": "Medium",
        "reasoning": [
            "Was active, then disengaged entirely — likely platform confusion or a loss event",
            "Beginners in win-back need a soft, non-promotional re-entry path to rebuild confidence",
            "Incentive paired with a guided path outperforms a generic 'we miss you' message",
        ],
    },
    ("win_back", "active_trader"): {
        "confidence": "High",
        "reasoning": [
            "High-frequency trader who stopped — almost certainly routing volume to a competitor",
            "Win-back window is short: platform attachment weakens rapidly after 14 days of inactivity",
            "New feature or live market event framing outperforms discount-based win-back offers",
        ],
    },
    ("win_back", "passive_investor"): {
        "confidence": "Low",
        "reasoning": [
            "Passive investors lapse silently — hard to distinguish intentional pause from true churn",
            "Re-engagement trigger must be event-based (dividend payout, portfolio milestone, market shift)",
            "Generic win-back emails have near-zero response rate for this profile; personalization is mandatory",
        ],
    },
}

def get_diagnosis(stage, utype):
    return DIAGNOSES.get((stage, utype), {"confidence": "Low", "reasoning": ["Insufficient data to diagnose."]})

# ─────────────────────────────────────────────────────────
# 8. Support / At-Risk Classification
# ─────────────────────────────────────────────────────────

def is_at_risk(row):
    return row["support_tickets_last_30d"] >= 3 or row["avg_response_time"] >= 24.0

# ─────────────────────────────────────────────────────────
# 7. AI Message Generation
# ─────────────────────────────────────────────────────────

FALLBACK_MESSAGES = {
    "education":  "We noticed you're just getting started — here's a quick resource to help you make your first confident move.",
    "alert":      "Markets are moving. Don't miss your opportunity — log in now to stay ahead.",
    "retention":  "We miss you! Your portfolio is waiting. Come back and see what's changed.",
    "support":    "We know things haven't been smooth. Our team is here — let's resolve this together.",
}

def generate_message(stage, utype, pain_point, msg_type, at_risk, api_key):
    if at_risk:
        msg_type = "support"
        pain_point = "Frustration due to unresolved support issues"

    if api_key:
        try:
            client = OpenAI(api_key=api_key)
            prompt = (
                f"You are a growth manager at a fintech trading app like Webull. "
                f"Write a 1–2 sentence personalized message for a user who is in the '{stage}' lifecycle stage, "
                f"categorized as a '{utype}'. "
                f"Their main pain point is: '{pain_point}'. "
                f"Tone: {msg_type}. Be concise, friendly, and specific to their situation."
            )
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=120,
                temperature=0.7,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            st.error(f"OpenAI error: {e}")

    return FALLBACK_MESSAGES.get(msg_type, FALLBACK_MESSAGES["retention"])

# ─────────────────────────────────────────────────────────
# Build full enriched dataframe
# ─────────────────────────────────────────────────────────

def build_enriched(df, api_key):
    rows = []
    for _, row in df.iterrows():
        stage  = assign_stage(row)
        utype  = row["user_type"]
        pain   = get_pain_point(stage, utype)
        action, channel, msg_type = get_decision(stage, utype)
        risk   = is_at_risk(row)
        bsig   = get_behavioral_signal(row, stage)
        diag   = get_diagnosis(stage, utype)
        if risk:
            action    = "Escalate to support + follow-up message"
            channel   = "email + in-app"
            msg_type  = "support"
        msg = generate_message(stage, utype, pain, msg_type, risk, api_key)
        rows.append({
            "user_id":                  row["user_id"],
            "lifecycle_stage":          stage,
            "user_type":                utype,
            "behavioral_signal":        bsig["signal"],
            "trigger":                  bsig["trigger"],
            "confidence":               diag["confidence"],
            "pain_point":               pain,
            "at_risk":                  risk,
            "recommended_action":       action,
            "channel":                  channel,
            "message_type":             msg_type,
            "ai_message":               msg,
            "days_since_signup":        row["days_since_signup"],
            "total_trades":             row["total_trades"],
            "support_tickets_last_30d": row["support_tickets_last_30d"],
            "avg_response_time":        row["avg_response_time"],
        })
    return pd.DataFrame(rows)

# ─────────────────────────────────────────────────────────
# UI
# ─────────────────────────────────────────────────────────

STAGE_ORDER = ["acquisition", "onboarding", "activation", "engagement", "retention", "inactive", "win_back"]
STAGE_COLORS = {
    "acquisition": "#4A90D9",
    "onboarding":  "#F5A623",
    "activation":  "#7ED321",
    "engagement":  "#417505",
    "retention":   "#2ECC71",
    "inactive":    "#E74C3C",
    "win_back":    "#9B59B6",
}

def stage_badge(stage):
    color = STAGE_COLORS.get(stage, "#888")
    return f'<span style="background:{color};color:white;padding:2px 8px;border-radius:10px;font-size:0.8em">{stage}</span>'

st.title("User Lifecycle Growth System")
st.caption("Behavioral Decision Engine · Fintech Platform · Growth & Lifecycle Team")

with st.sidebar:
    st.header("Configuration")
    api_key = st.text_input(
        "OpenAI API Key (optional)",
        type="password",
        value=os.environ.get("OPENAI_API_KEY", ""),
        help="Leave blank to use fallback messages",
    )
    n_users = st.slider("Number of simulated users", 10, 200, 50, 10)
    selected_stages = st.multiselect(
        "Filter by lifecycle stage",
        options=STAGE_ORDER,
        default=STAGE_ORDER,
    )
    selected_types = st.multiselect(
        "Filter by user type",
        options=USER_TYPES,
        default=USER_TYPES,
    )
    show_at_risk = st.checkbox("Show at-risk users only", value=False)
    run_btn = st.button("Generate / Refresh", type="primary")

if "enriched" not in st.session_state or run_btn:
    with st.spinner("Building lifecycle pipeline..."):
        raw_df = generate_users(n_users)
        enriched = build_enriched(raw_df, api_key if api_key else None)
        st.session_state["enriched"] = enriched

enriched = st.session_state["enriched"]

campaign_df = simulate_campaign(enriched)

exp_df = run_experiments()

# Apply filters
filtered = enriched[
    enriched["lifecycle_stage"].isin(selected_stages) &
    enriched["user_type"].isin(selected_types)
]
if show_at_risk:
    filtered = filtered[filtered["at_risk"]]

# ─────────────────────────────────────────────────────────
# 9. Metrics Dashboard
# ─────────────────────────────────────────────────────────

st.subheader("Metrics Dashboard")

total = len(enriched)
stage_counts = enriched["lifecycle_stage"].value_counts()

activation_n = stage_counts.get("activation", 0) + stage_counts.get("engagement", 0) + stage_counts.get("retention", 0)
inactive_n   = stage_counts.get("inactive", 0) + stage_counts.get("win_back", 0)
at_risk_n    = enriched["at_risk"].sum()
avg_resp     = enriched["avg_response_time"].mean()

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Total Users",       total)
col2.metric("Activation Rate",   f"{activation_n/total*100:.1f}%")
col3.metric("Inactive Rate",     f"{inactive_n/total*100:.1f}%")
col4.metric("At-Risk Users",     f"{at_risk_n/total*100:.1f}%")
col5.metric("Avg Response Time", f"{avg_resp:.1f}h")

# ─────────────────────────────────────────────────────────
# Growth Impact Dashboard
# ─────────────────────────────────────────────────────────

st.subheader("📊 Growth Impact Dashboard")

avg_conv     = campaign_df["conversion_rate"].mean()
best_stage   = campaign_df.groupby("lifecycle_stage")["conversion_rate"].mean().idxmax()
avg_uplift   = exp_df["Uplift %"].mean()
ob_uplift    = exp_df[exp_df["Segment"].str.startswith("onboarding")]["Uplift %"].mean()

gi1, gi2, gi3, gi4 = st.columns(4)
gi1.metric("Avg Conversion Rate",   f"{avg_conv:.1%}")
gi2.metric("Best Performing Stage", best_stage)
gi3.metric("Avg Experiment Uplift", f"{avg_uplift:.1f}%")
gi4.metric("Est. Activation Lift",  f"{ob_uplift:.1f}%")

# ─────────────────────────────────────────────────────────
# 3. Conversion Funnel
# ─────────────────────────────────────────────────────────

st.subheader("Lifecycle Funnel & Conversion Insights")

funnel_data = []
for stage in STAGE_ORDER:
    count = stage_counts.get(stage, 0)
    funnel_data.append({"Stage": stage, "Users": count, "% of Total": round(count / total * 100, 1)})
funnel_df = pd.DataFrame(funnel_data)

col_a, col_b = st.columns([2, 3])

with col_a:
    st.dataframe(
        funnel_df.style.background_gradient(subset=["Users"], cmap="Blues"),
        use_container_width=True,
        hide_index=True,
    )

with col_b:
    st.bar_chart(funnel_df.set_index("Stage")["Users"], color="#4A90D9")
    st.caption("Drop-off is highest between onboarding → activation (users who never trade) and engagement → inactive.")

# ─────────────────────────────────────────────────────────
# 10. User Table
# ─────────────────────────────────────────────────────────

st.subheader(f"User Decision Feed  ·  {len(filtered)} users")
st.caption("Each row is a decision: behavioral signal → diagnosis → recommended action.")

display_cols = [
    "user_id", "lifecycle_stage", "user_type",
    "behavioral_signal", "confidence", "at_risk",
    "pain_point", "recommended_action", "channel", "message_type", "ai_message",
]

def highlight_risk(row):
    if row.get("At Risk", row.get("at_risk", False)):
        return ["background-color: #ffeaea"] * len(row)
    return [""] * len(row)

styled = (
    filtered[display_cols]
    .rename(columns={
        "user_id":            "User ID",
        "lifecycle_stage":    "Stage",
        "user_type":          "User Type",
        "behavioral_signal":  "Signal",
        "confidence":         "Confidence",
        "at_risk":            "At Risk",
        "pain_point":         "Diagnosis",
        "recommended_action": "Action",
        "channel":            "Channel",
        "message_type":       "Msg Type",
        "ai_message":         "Message",
    })
    .style.apply(highlight_risk, axis=1)
)

st.dataframe(styled, use_container_width=True, hide_index=True, height=500)

# ─────────────────────────────────────────────────────────
# 📤 Campaign Simulation
# ─────────────────────────────────────────────────────────

st.subheader("📤 Campaign Simulation")

camp_display = (
    campaign_df[campaign_df["lifecycle_stage"].isin(selected_stages)]
    [["user_id", "lifecycle_stage", "recommended_action", "open_rate", "click_rate", "conversion_rate"]]
    .rename(columns={
        "user_id":            "User ID",
        "lifecycle_stage":    "Stage",
        "recommended_action": "Action",
        "open_rate":          "Open Rate",
        "click_rate":         "Click Rate",
        "conversion_rate":    "Conv Rate",
    })
)
st.dataframe(
    camp_display.style.background_gradient(subset=["Conv Rate"], cmap="Greens"),
    use_container_width=True,
    hide_index=True,
    height=400,
)

# ─────────────────────────────────────────────────────────
# 🧪 Experiment Results
# ─────────────────────────────────────────────────────────

st.subheader("🧪 Experiment Results")

_max_uplift = exp_df["Uplift %"].max()

def highlight_best_uplift(row):
    if row["Uplift %"] == _max_uplift:
        return ["background-color: #d4edda"] * len(row)
    return [""] * len(row)

exp_display = exp_df.copy()
exp_display["Baseline"] = exp_display["Baseline"].map("{:.1%}".format)
exp_display["Improved"] = exp_display["Improved"].map("{:.1%}".format)
exp_display["Status"]   = exp_display["Uplift %"].apply(
    lambda x: "✅ Effective" if x >= UPLIFT_THRESHOLD else "⚠️ Needs optimization"
)

st.dataframe(
    exp_display.style.apply(highlight_best_uplift, axis=1),
    use_container_width=True,
    hide_index=True,
    height=400,
)

# ─────────────────────────────────────────────────────────
# 🔁 Strategy Insights
# ─────────────────────────────────────────────────────────

st.subheader("🔁 Strategy Insights")

for insight in generate_strategy_insights(exp_df, enriched):
    st.markdown(f"- {insight}")

# ─────────────────────────────────────────────────────────
# Behavioral Diagnosis · Segment View
# ─────────────────────────────────────────────────────────

st.subheader("🔬 Behavioral Diagnosis · Segment View")
st.caption("Select a segment to see the full behavioral decision chain: signal → diagnosis → action.")

col_s1, col_s2 = st.columns(2)
with col_s1:
    sel_stage = st.selectbox("Lifecycle Stage", STAGE_ORDER)
with col_s2:
    sel_type = st.selectbox("User Type", USER_TYPES)

seg = enriched[
    (enriched["lifecycle_stage"] == sel_stage) &
    (enriched["user_type"] == sel_type)
]

if seg.empty:
    st.info("No users in this segment within the current dataset. Increase user count or adjust filters.")
else:
    diag              = get_diagnosis(sel_stage, sel_type)
    pain              = get_pain_point(sel_stage, sel_type)
    action, channel, msg_type = get_decision(sel_stage, sel_type)
    sig_label         = seg["behavioral_signal"].iloc[0]
    sample_trigger    = seg["trigger"].iloc[0]
    n_seg             = len(seg)
    conf              = diag["confidence"]

    st.caption(f"{n_seg} users  ·  {sel_stage}  ·  {sel_type}")
    st.divider()

    # ── Section 1 + 2: Behavioral Signals | Diagnosis ──
    col_b, col_d = st.columns(2)

    with col_b:
        st.markdown("**① Behavioral Signals**")
        st.markdown(
            f'<code style="font-size:0.9em;background:#f0f2f6;padding:2px 8px;'
            f'border-radius:6px">{sig_label}</code>',
            unsafe_allow_html=True,
        )
        st.caption(sample_trigger)
        st.markdown("")

        signal_stats = pd.DataFrame({
            "Metric": [
                "Avg days since signup",
                "Avg lifetime trades",
                "Avg support tickets (30d)",
                "At-risk rate",
            ],
            "Segment value": [
                f"{seg['days_since_signup'].mean():.0f} days",
                f"{seg['total_trades'].mean():.1f} trades",
                f"{seg['support_tickets_last_30d'].mean():.1f}",
                f"{seg['at_risk'].mean()*100:.0f}% of segment",
            ],
        })
        st.dataframe(signal_stats, use_container_width=True, hide_index=True)

    with col_d:
        st.markdown("**② Diagnosis**")
        st.markdown(f"**{pain}**")

        _conf_bg   = {"High": "#d4edda", "Medium": "#fff3cd", "Low": "#f8d7da"}.get(conf, "#eee")
        _conf_fg   = {"High": "#155724", "Medium": "#856404", "Low": "#721c24"}.get(conf, "#333")
        st.markdown(
            f'<span style="background:{_conf_bg};color:{_conf_fg};padding:3px 12px;'
            f'border-radius:12px;font-size:0.85em;font-weight:600">Confidence: {conf}</span>',
            unsafe_allow_html=True,
        )
        st.markdown("")
        st.markdown("**Why we believe this:**")
        for reason in diag["reasoning"]:
            st.markdown(f"- {reason}")

    st.divider()

    # ── Section 3 + 4: Recommended Action | Outreach ──
    col_a, col_o = st.columns(2)

    with col_a:
        st.markdown("**③ Recommended Action**")
        st.markdown(f"➜ &nbsp; {action}", unsafe_allow_html=True)
        st.caption(f"Time trigger: {sample_trigger}")

    with col_o:
        st.markdown("**④ Outreach**")
        st.markdown(f"**Channel:** `{channel}`  ·  **Type:** `{msg_type}`")
        st.markdown("")
        sample_msg = seg["ai_message"].iloc[0]
        st.info(f'*"{sample_msg}"*')

    st.divider()

    # ── Section 5: Segment Users ──
    st.markdown("**⑤ Segment Users**")
    st.dataframe(
        seg[[
            "user_id", "behavioral_signal", "trigger",
            "days_since_signup", "total_trades",
            "support_tickets_last_30d", "avg_response_time",
            "confidence", "at_risk",
        ]].rename(columns={
            "user_id":                    "User ID",
            "behavioral_signal":          "Signal",
            "trigger":                    "Time Trigger",
            "days_since_signup":          "Days Since Signup",
            "total_trades":               "Lifetime Trades",
            "support_tickets_last_30d":   "Support Tickets",
            "avg_response_time":          "Avg Response Time",
            "confidence":                 "Confidence",
            "at_risk":                    "At Risk",
        }),
        use_container_width=True,
        hide_index=True,
    )

# ─────────────────────────────────────────────────────────
# Footer
# ─────────────────────────────────────────────────────────

st.divider()
st.caption(
    "Decisions are driven by first-party behavioral data (trades, funding, support history). "
    "Tools like Perplexity can supplement market/competitor research, but lifecycle logic lives here. "
    "This system is not a CRM — it is a behavioral decision engine."
)
