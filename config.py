"""All the settings in one place so nothing is hidden inside the scripts."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
EXTERNAL = ROOT / "data" / "external"
RESULTS = ROOT / "results"
CHARTS = RESULTS / "charts"

# FRED series ids (all free, no API key needed)
FRED_SERIES = {
    "FEDFUNDS": "effective fed funds rate, monthly",
    "DFF": "effective fed funds rate, daily",
    "DFEDTARU": "fed funds target, upper bound, daily",
    "PCEPILFE": "core PCE price index, monthly",
    "GDPC1": "real GDP, quarterly",
    "GDPPOT": "CBO real potential GDP, quarterly",
    "DGS2": "2y treasury yield, daily",
    "DGS10": "10y treasury yield, daily",
    "DGS3MO": "3m treasury yield, daily",
}

# ---- taylor rule ----
START = "1990-01-01"
INFLATION_TARGET = 2.0
R_STAR = 1.0        # neutral real rate (see README for why)
A_INFL = 0.5        # weight on inflation gap
A_GAP = 0.5         # weight on output gap
ZLB_LEVEL = 0.5     # treat actual rate below this as "at the zero lower bound"

# ---- event study ----
SURPRISE_THRESHOLD_BP = 15   # |surprise proxy| above this = "surprise"
N_BOOTSTRAP = 10000

# ---- signal test ----
HORIZON_DAYS = 5             # trading days held after the meeting day
COST_BP = 0.5                # round trip cost per trade, in yield bp
SPLIT_DATE = "2021-01-01"    # train before, test from this date
THRESHOLDS = [0.0, 0.25, 0.5, 0.75, 1.0]   # candidate gap thresholds (pp)
LAG_DAYS = 45                # GDP / potential assumed known this long after quarter end
MEETINGS_PER_YEAR = 8

SEED = 42
