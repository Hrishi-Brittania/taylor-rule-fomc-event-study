"""Part 2: how does the 2y treasury yield react to FOMC decisions?

Window: close of the trading day before the meeting -> close of decision day.
(decisions come out at 2pm, so the daily close catches them)

No fed funds futures on FRED, so the "surprise" is a rough proxy:
    surprise = actual change in the target rate - what the 3m bill was hinting at
where the hint = 3m bill yield - effective fed funds rate on the day before.
If you have a proper surprise series, drop it in data/external/mp_surprises.csv
(columns: date, surprise_bp) and it is used instead.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

from config import (CHARTS, EXTERNAL, N_BOOTSTRAP, RESULTS, SEED,
                    SURPRISE_THRESHOLD_BP)
from get_data import load


def build_events():
    dates = pd.read_csv(EXTERNAL / "fomc_dates.csv", comment="#", parse_dates=["date"])
    dates = dates[dates["scheduled"] == 1]["date"]

    y2, y10 = load("DGS2"), load("DGS10")
    target, dff, b3 = load("DFEDTARU"), load("DFF"), load("DGS3MO")

    rows = []
    for t in dates:
        if t not in y2.index or t not in y10.index:
            print(f"  skipping {t.date()}: no yield data that day")
            continue
        before = y2.index[y2.index < t]
        after = y2.index[y2.index > t]
        if len(before) == 0:
            continue
        prev = before[-1]
        nxt = after[0] if len(after) else t

        target_change = target.asof(nxt) - target.asof(prev)       # pp
        tilt = b3.asof(prev) - dff.asof(prev)                       # pp
        rows.append({
            "date": t,
            "d2y_bp": (y2[t] - y2[prev]) * 100,
            "d10y_bp": (y10[t] - y10[prev]) * 100,
            "target_change_bp": target_change * 100,
            "market_hint_bp": tilt * 100,
        })
    ev = pd.DataFrame(rows).set_index("date")
    ev["surprise_bp"] = ev["target_change_bp"] - ev["market_hint_bp"]

    ext = EXTERNAL / "mp_surprises.csv"
    if ext.exists():
        e = pd.read_csv(ext, parse_dates=["date"]).set_index("date")["surprise_bp"]
        ev["surprise_bp"] = e.reindex(ev.index)
        ev = ev.dropna(subset=["surprise_bp"])
        print("  using external surprise series from mp_surprises.csv")

    ev["type"] = np.where(ev["surprise_bp"].abs() >= SURPRISE_THRESHOLD_BP,
                          "surprise", "expected")
    return ev


def describe(label, x):
    x = x.dropna()
    n = len(x)
    if n < 2:
        return {"group": label, "n": n}
    t, p = stats.ttest_1samp(x, 0.0)
    return {"group": label, "n": n,
            "mean_bp": x.mean(), "median_bp": x.median(), "std_bp": x.std(),
            "mean_abs_bp": x.abs().mean(), "t_stat": t, "p_value": p}


def placebo_test(ev, y2, rng):
    """Are meeting days more volatile than random days? bootstrap."""
    d = (y2.diff() * 100).dropna()
    d = d[(d.index >= ev.index.min()) & (d.index <= ev.index.max())]
    other = d[~d.index.isin(ev.index)].abs().values
    observed = ev["d2y_bp"].abs().mean()
    draws = rng.choice(other, size=(N_BOOTSTRAP, len(ev)), replace=True).mean(axis=1)
    return observed, other.mean(), float((draws >= observed).mean())


def make_charts(ev):
    fig, ax = plt.subplots(figsize=(8, 5.5))
    colors = ev["type"].map({"surprise": "tab:red", "expected": "tab:blue"})
    ax.scatter(ev["surprise_bp"], ev["d2y_bp"], c=colors, alpha=0.7)
    if len(ev) > 3:
        b, a = np.polyfit(ev["surprise_bp"], ev["d2y_bp"], 1)
        xs = np.linspace(ev["surprise_bp"].min(), ev["surprise_bp"].max(), 50)
        ax.plot(xs, a + b * xs, color="black", lw=1)
    ax.axhline(0, color="grey", lw=0.5)
    ax.axvline(0, color="grey", lw=0.5)
    ax.set_xlabel("surprise proxy (bp)  [red = above threshold]")
    ax.set_ylabel("2y yield change on decision day (bp)")
    ax.set_title("2y yield reaction vs surprise proxy")
    fig.tight_layout()
    fig.savefig(CHARTS / "event_surprise_scatter.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    data = [ev.loc[ev["type"] == k, "d2y_bp"].abs() for k in ("expected", "surprise")]
    ax.boxplot(data)
    ax.set_xticklabels(["expected", "surprise"])
    ax.set_ylabel("|2y yield change| (bp)")
    ax.set_title("Size of the reaction: expected vs surprise decisions")
    fig.tight_layout()
    fig.savefig(CHARTS / "event_reaction_by_type.png", dpi=150)
    plt.close(fig)


def main():
    CHARTS.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    print("\n=== Event study ===")
    ev = build_events()
    ev.round(2).to_csv(RESULTS / "event_study_events.csv")

    out = []
    out.append(describe("all meetings: 2y change", ev["d2y_bp"]))
    for k in ("expected", "surprise"):
        out.append(describe(f"{k}: 2y change", ev.loc[ev["type"] == k, "d2y_bp"]))
    out.append(describe("all meetings: 10y change", ev["d10y_bp"]))
    table = pd.DataFrame(out).round(3)
    table.to_csv(RESULTS / "event_study_table.csv", index=False)
    print(table.to_string(index=False))

    lines = []
    # surprise vs expected, size of reaction
    a = ev.loc[ev["type"] == "surprise", "d2y_bp"].abs()
    b = ev.loc[ev["type"] == "expected", "d2y_bp"].abs()
    if len(a) < 5 or len(b) < 5:
        lines.append(f"Surprise vs expected test skipped: groups too small ({len(a)} surprise, {len(b)} expected). "
                     "Try a lower SURPRISE_THRESHOLD_BP in config.py or load a proper surprise series.")
    else:
        t, p = stats.ttest_ind(a, b, equal_var=False)
        lines.append(f"Welch t-test on |2y move|, surprise ({len(a)}) vs expected ({len(b)}): "
                     f"{a.mean():.1f}bp vs {b.mean():.1f}bp, t={t:.2f}, p={p:.3f}")

    # regression: yield change on the surprise proxy (robust SEs)
    X = sm.add_constant(ev["surprise_bp"])
    res = sm.OLS(ev["d2y_bp"], X).fit(cov_type="HC1")
    lines.append(f"OLS d2y = a + b*surprise: b={res.params['surprise_bp']:.3f} "
                 f"(se {res.bse['surprise_bp']:.3f}, p={res.pvalues['surprise_bp']:.3f}), "
                 f"R2={res.rsquared:.3f}, n={int(res.nobs)}")

    # placebo
    obs, base, p = placebo_test(ev, load("DGS2"), rng)
    lines.append(f"Placebo: mean |2y move| on meeting days {obs:.1f}bp vs {base:.1f}bp on other days, "
                 f"bootstrap p={p:.3f}")

    print()
    for l in lines:
        print(" ", l)
    (RESULTS / "event_study_tests.txt").write_text("\n".join(lines) + "\n")

    make_charts(ev)


if __name__ == "__main__":
    main()
