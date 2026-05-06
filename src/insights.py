UPLIFT_THRESHOLD = 20.0  # realistic ceiling for 5–35% uplift range


def generate_strategy_insights(exp_df, enriched_df):
    """
    Analyses experiment results and the enriched user dataframe to produce
    a list of actionable insight strings (markdown-formatted).

    Args:
        exp_df:      DataFrame from run_experiments() with Segment / Uplift % columns.
        enriched_df: Enriched user dataframe with at_risk column.

    Returns:
        List of insight strings ready for st.markdown().
    """
    worst_seg = exp_df.loc[exp_df["Uplift %"].idxmin(), "Segment"]
    best_seg  = exp_df.loc[exp_df["Uplift %"].idxmax(), "Segment"]
    needs_opt = exp_df[exp_df["Uplift %"] < UPLIFT_THRESHOLD]["Segment"].tolist()
    ob_low    = [s for s in needs_opt if s.startswith("onboarding")]

    insights = []

    if ob_low:
        insights.append(
            "**Onboarding segments** show low conversion uplift — improve the "
            "first-trade education flow and reduce friction in account funding."
        )

    insights.append(
        f"**{best_seg}** has the highest experiment uplift — scale this channel "
        "and message type as a proven playbook."
    )

    insights.append(
        f"**{worst_seg}** responds least to current campaigns — test a different "
        "tone or shift to an alternative channel (e.g. push → in-app)."
    )

    if enriched_df["at_risk"].mean() > 0.3:
        insights.append(
            "**High at-risk user rate detected** — prioritize support response "
            "time before launching re-engagement campaigns."
        )

    return insights
