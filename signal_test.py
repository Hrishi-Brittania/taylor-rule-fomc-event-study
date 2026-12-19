"""Part 3: turn the Taylor rule into a signal and test it out of sample.

Hypothesis (written down BEFORE looking at results):
    if the Taylor rule says the policy rate should be higher than it is,
    short-end yields drift up around the meeting. If lower, they drift down.

    position = +1 (yields up)   if rule - actual >  X
               -1 (yields down) if rule - actual < -X
                0 otherwise
    pnl (bp)  = position * change in 2y yield - cost

Entry at close the day before the meeting, exit HORIZON_DAYS trading days
after the meeting day. X is chosen on the training period only and then
frozen for the test period.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from config import (CHARTS, COST_BP, EXTERNAL, HORIZON_DAYS, LAG_DAYS,
                    MEETINGS_PER_YEAR, N_BOOTSTRAP, RESULTS, SEED, SPLIT_DATE,
                    THRESHOLDS)
from get_data import load
from taylor_rule import build_quarterly


def build_dataset():
    q = build_quarterly()
    # a quarter's gdp / inflation is only known some weeks after it ends
    avail = q.index.to_timestamp(how="end").normalize() + pd.Timedelta(days=LAG_DAYS)
    rule = pd.Series(q["rule_floored"].values, index=avail).sort_index()

    y2, dff = load("DGS2"), load("DFF")
    dates = pd.read_csv(EXTERNAL / "fomc_dates.csv", comment="#", parse_dates=["date"])
    dates = dates[dates["scheduled"] == 1]["date"]

    rows = []
    idx = y2.index
    for t in dates:
        if t not in idx:
            continue
        i = idx.get_loc(t)
        if i == 0 or i + HORIZON_DAYS >= len(idx):
            continue            # not enough days after the meeting yet
        prev = idx[i - 1]
        known_rule = rule.asof(prev)
        if pd.isna(known_rule):
            continue
        rows.append({
            "date": t,
            "rule_gap": known_rule - dff.asof(prev),     # pp, >0 = rule says higher
            "dy_bp": (y2.iloc[i + HORIZON_DAYS] - y2[prev]) * 100,
        })
    return pd.DataFrame(rows).set_index("date")


def positions(gap, x):
    return np.where(gap > x, 1, np.where(gap < -x, -1, 0))


def evaluate(df, x):
    pos = positions(df["rule_gap"].values, x)
    pnl = pos * df["dy_bp"].values - COST_BP * np.abs(pos)
    return pos, pnl


def metrics(df, x):
    pos, pnl = evaluate(df, x)
    traded = pos != 0
    n_trades = int(traded.sum())
    out = {"threshold": x, "meetings": len(df), "trades": n_trades}
    if n_trades < 2:
        return out
    gross = pos * df["dy_bp"].values
    cum = np.cumsum(pnl)
    out.update({
        "hit_rate": float((gross[traded] > 0).mean()),
        "mean_net_bp": float(pnl[traded].mean()),
        "std_bp": float(pnl[traded].std(ddof=1)),
        "t_stat": float(pnl[traded].mean() / (pnl[traded].std(ddof=1) / np.sqrt(n_trades))),
        "sharpe_ann": float(pnl.mean() / pnl.std(ddof=1) * np.sqrt(MEETINGS_PER_YEAR))
                      if pnl.std(ddof=1) > 0 else np.nan,
        "total_net_bp": float(pnl.sum()),
        "max_drawdown_bp": float((cum - np.maximum.accumulate(cum)).min()),
    })
    return out


def permutation_p(df, x, rng):
    """If the signal had no skill, shuffling the outcomes shouldn't matter."""
    pos = positions(df["rule_gap"].values, x)
    dy = df["dy_bp"].values
    obs = (pos * dy - COST_BP * np.abs(pos)).mean()
    count = 0
    for _ in range(N_BOOTSTRAP):
        shuffled = rng.permutation(dy)
        if (pos * shuffled - COST_BP * np.abs(pos)).mean() >= obs:
            count += 1
    return count / N_BOOTSTRAP


def main():
    CHARTS.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    print("\n=== Signal test ===")

    df = build_dataset()
    df.round(3).to_csv(RESULTS / "signal_dataset.csv")
    train = df[df.index < SPLIT_DATE]
    test = df[df.index >= SPLIT_DATE]
    print(f"  meetings: {len(df)}  (train {len(train)}, test {len(test)}, split {SPLIT_DATE})")

    # pick the threshold on train only
    grid = pd.DataFrame([metrics(train, x) for x in THRESHOLDS])
    print("\n  training grid:")
    print(grid.round(3).to_string(index=False))
    valid = grid.dropna(subset=["mean_net_bp"])
    best_x = float(valid.loc[valid["mean_net_bp"].idxmax(), "threshold"])
    print(f"\n  chosen threshold (best mean net pnl in train): {best_x}")

    train_m = metrics(train, best_x)
    test_m = metrics(test, best_x)
    result = pd.DataFrame([{"sample": "train", **train_m}, {"sample": "test", **test_m}])
    result.round(3).to_csv(RESULTS / "signal_results.csv", index=False)

    # simple benchmarks and a check on the raw relationship
    lines = []
    for name, d in (("train", train), ("test", test)):
        rho, p = stats.spearmanr(d["rule_gap"], d["dy_bp"])
        lines.append(f"{name}: spearman(rule_gap, {HORIZON_DAYS}d 2y change) = {rho:.3f} (p={p:.3f}, n={len(d)})")
    lines.append(f"test: always long yields {test['dy_bp'].mean() - COST_BP:.2f}bp/meeting, "
                 f"always short {-test['dy_bp'].mean() - COST_BP:.2f}bp/meeting (net of cost)")
    if test_m.get("trades", 0) >= 2:
        pp = permutation_p(test, best_x, rng)
        lines.append(f"test permutation p-value (mean net pnl vs shuffled outcomes): {pp:.3f}")

    print("\n  results:")
    print(result.round(3).to_string(index=False))
    print()
    for l in lines:
        print(" ", l)
    (RESULTS / "signal_tests.txt").write_text("\n".join(lines) + "\n")

    # chart: cumulative net pnl across train and test with the same threshold
    pos, pnl = evaluate(df, best_x)
    cum = pd.Series(np.cumsum(pnl), index=df.index)
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(cum.index, cum.values, drawstyle="steps-post")
    ax.axvline(pd.Timestamp(SPLIT_DATE), color="red", ls="--", label="train | test")
    ax.axhline(0, color="grey", lw=0.5)
    ax.set_ylabel("cumulative net pnl (yield bp)")
    ax.set_title(f"Taylor-gap signal, threshold {best_x}pp, cost {COST_BP}bp/trade")
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHARTS / "signal_cumulative_pnl.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
