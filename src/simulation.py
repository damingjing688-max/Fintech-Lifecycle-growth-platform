import random
import pandas as pd

# Additive lift per stage reflects real-world campaign response curves:
# users closer to value realisation convert meaningfully better.
_STAGE_LIFT = {
    "retention":  0.10,
    "engagement": 0.07,
    "activation": 0.04,
    "onboarding": 0.02,
    "acquisition": 0.00,
    "inactive":   -0.01,
    "win_back":   -0.01,
}


def simulate_campaign(df):
    """
    Takes the enriched dataframe and returns a campaign performance dataframe
    with open_rate, click_rate, and conversion_rate per user.

    Conversion logic:
      base     = uniform(0.02, 0.08)          — shared noise floor
      +lift    = stage-specific additive delta — reflects behavioural readiness
      -penalty = 0.02 if user is at-risk      — frustrated users convert less
      clamped  to [0.01, 0.25]
    """
    rng = random.Random(99)
    rows = []
    for _, row in df.iterrows():
        stage      = row["lifecycle_stage"]
        base_open  = round(rng.uniform(0.2, 0.6), 3)
        base_click = round(rng.uniform(0.05, 0.3), 3)
        conv       = rng.uniform(0.02, 0.08) + _STAGE_LIFT.get(stage, 0.0)
        if row["at_risk"]:
            conv -= 0.02
        conv = max(0.01, min(conv, 0.25))
        rows.append({
            "user_id":            row["user_id"],
            "lifecycle_stage":    stage,
            "recommended_action": row["recommended_action"],
            "open_rate":          base_open,
            "click_rate":         base_click,
            "conversion_rate":    round(conv, 3),
        })
    return pd.DataFrame(rows)
