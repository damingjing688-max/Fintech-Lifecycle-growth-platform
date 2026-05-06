import random
import pandas as pd

_STAGE_ORDER = [
    "acquisition", "onboarding", "activation",
    "engagement", "retention", "inactive", "win_back",
]
_USER_TYPES = ["beginner", "active_trader", "passive_investor"]

# Deterministic seed per (stage, user_type) pair — avoids hash randomisation
# across Python processes while keeping each segment distinct.
_EXP_SEEDS = {
    (s, u): i
    for i, (s, u) in enumerate(
        (s, u) for s in _STAGE_ORDER for u in _USER_TYPES
    )
}


def simulate_experiment(stage, user_type):
    """
    Returns (baseline_conversion, improved_conversion, uplift_pct) for a
    given lifecycle stage and user type.

    Uplift logic:
      ratio  = uniform(0.05, 0.25)       — base relative improvement
      +0.05  for retention / engagement  — high-intent users respond more
      -0.02  for inactive / win_back     — disengaged users are harder to move
      clamped to 0.35 (35% max uplift)
      improved = baseline * (1 + ratio)
      uplift_pct returned as 0–100 scale for UI compatibility
    """
    rng          = random.Random(_EXP_SEEDS.get((stage, user_type), 0))
    baseline     = round(rng.uniform(0.03, 0.12), 3)
    uplift_ratio = rng.uniform(0.05, 0.25)
    if stage in ("retention", "engagement"):
        uplift_ratio += 0.05
    elif stage in ("inactive", "win_back"):
        uplift_ratio -= 0.02
    uplift_ratio = min(uplift_ratio, 0.35)
    improved     = round(baseline * (1 + uplift_ratio), 3)
    uplift_pct   = round(uplift_ratio * 100, 1)
    return baseline, improved, uplift_pct


def run_experiments():
    """
    Runs simulate_experiment for every (stage, user_type) combination and
    returns a dataframe with columns: Segment, Baseline, Improved, Uplift %.
    """
    rows = []
    for s in _STAGE_ORDER:
        for u in _USER_TYPES:
            b, im, up = simulate_experiment(s, u)
            rows.append({
                "Segment":   f"{s} · {u}",
                "Baseline":  b,
                "Improved":  im,
                "Uplift %":  up,
            })
    return pd.DataFrame(rows)
