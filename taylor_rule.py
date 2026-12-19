"""Part 1: Taylor rule vs the actual fed funds rate.

rule = r* + pi + 0.5 * (pi - 2) + 0.5 * output_gap

pi          = core PCE inflation, year on year
output gap  = 100 * ln(real GDP / CBO potential GDP)
actual      = fed funds rate, quarterly average
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import (A_GAP, A_INFL, CHARTS, INFLATION_TARGET, R_STAR, RESULTS,
                    START, ZLB_LEVEL)
from get_data import load


def taylor(infl, gap, r_star=R_STAR, a_infl=A_INFL, a_gap=A_GAP):
    return r_star + infl + a_infl * (infl - INFLATION_TARGET) + a_gap * gap


def quarterly_mean(s, full_quarters_only=True):
    """Average a monthly series by quarter, dropping a half finished last quarter."""
    g = s.groupby(s.index.to_period("Q"))
    out = g.mean()
    if full_quarters_only:
        out = out[g.count() == 3]
    return out


def build_quarterly():
    core = quarterly_mean(load("PCEPILFE"))
    infl = 100 * (core / core.shift(4) - 1)

    gdp = load("GDPC1")
    pot = load("GDPPOT")
    gdp.index = gdp.index.to_period("Q")
    pot.index = pot.index.to_period("Q")
    gap = 100 * np.log(gdp / pot)

    actual = quarterly_mean(load("FEDFUNDS"))

    df = pd.DataFrame({"actual": actual, "inflation": infl, "output_gap": gap}).dropna()
    df = df[df.index >= pd.Period(START, "Q")]

    df["rule"] = taylor(df["inflation"], df["output_gap"])
    df["rule_floored"] = df["rule"].clip(lower=0)            # can't go below zero in practice
    df["rule_gap1"] = taylor(df["inflation"], df["output_gap"], a_gap=1.0)   # Taylor 1999
    df["rule_rstar_05"] = taylor(df["inflation"], df["output_gap"], r_star=0.5)
    df["rule_rstar_2"] = taylor(df["inflation"], df["output_gap"], r_star=2.0)
    df["deviation"] = df["actual"] - df["rule"]              # >0 = Fed tighter than rule
    df["zlb"] = df["actual"] < ZLB_LEVEL
    return df


def rmse(x):
    return float(np.sqrt((x ** 2).mean()))


def subperiod_table(df):
    periods = {
        "1990-1999 (Greenspan, post-recession)": ("1990Q1", "1999Q4"),
        "2000-2002 (dot-com bust)": ("2000Q1", "2002Q4"),
        "2003-2005 (the 'too low for too long' years)": ("2003Q1", "2005Q4"),
        "2006-2007": ("2006Q1", "2007Q4"),
        "2008-2015 (crisis + zero lower bound)": ("2008Q1", "2015Q4"),
        "2016-2019 (normalisation)": ("2016Q1", "2019Q4"),
        "2020-2021 (covid, zero rates)": ("2020Q1", "2021Q4"),
        "2022 onwards (inflation shock + hikes)": ("2022Q1", "2099Q4"),
    }
    rows = []
    for name, (a, b) in periods.items():
        sub = df.loc[pd.Period(a, "Q"):pd.Period(b, "Q")]
        if len(sub) == 0:
            continue
        rows.append({"period": name, "quarters": len(sub),
                     "avg_actual": sub["actual"].mean(),
                     "avg_rule": sub["rule"].mean(),
                     "avg_deviation": sub["deviation"].mean(),
                     "rmse": rmse(sub["deviation"])})
    return pd.DataFrame(rows).round(2)


def make_charts(df):
    x = df.index.to_timestamp()

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8), sharex=True,
                                   gridspec_kw={"height_ratios": [2, 1]})
    ax1.plot(x, df["actual"], label="actual fed funds (qtr avg)", lw=2)
    ax1.plot(x, df["rule"], label="Taylor rule (r*=1, 0.5/0.5)", lw=1.8, ls="--")
    ax1.axhline(0, color="grey", lw=0.5)
    ax1.set_ylabel("% per year")
    ax1.set_title("Taylor rule vs actual fed funds rate")
    ax1.legend(loc="upper right")

    ax2.fill_between(x, df["deviation"], 0, where=df["deviation"] >= 0,
                     color="tab:red", alpha=0.5, label="Fed tighter than rule")
    ax2.fill_between(x, df["deviation"], 0, where=df["deviation"] < 0,
                     color="tab:blue", alpha=0.5, label="Fed looser than rule")
    ax2.axhline(0, color="black", lw=0.7)
    ax2.set_ylabel("actual - rule (pp)")
    ax2.set_title("Gap between actual and rule")
    ax2.legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(CHARTS / "taylor_rule_vs_actual.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(x, df["actual"], label="actual", lw=2, color="black")
    ax.plot(x, df["rule_rstar_05"], label="rule, r*=0.5", lw=1.3)
    ax.plot(x, df["rule"], label="rule, r*=1.0 (baseline)", lw=1.3)
    ax.plot(x, df["rule_rstar_2"], label="rule, r*=2.0 (Taylor 1993)", lw=1.3)
    ax.plot(x, df["rule_gap1"], label="rule, gap weight 1.0", lw=1.3, ls=":")
    ax.axhline(0, color="grey", lw=0.5)
    ax.set_title("How much the answer depends on the assumptions")
    ax.set_ylabel("% per year")
    ax.legend(ncol=2)
    fig.tight_layout()
    fig.savefig(CHARTS / "taylor_rule_sensitivity.png", dpi=150)
    plt.close(fig)


def main():
    CHARTS.mkdir(parents=True, exist_ok=True)
    df = build_quarterly()
    df.index = df.index.astype(str)
    df.round(3).to_csv(RESULTS / "taylor_rule_quarterly.csv", index_label="quarter")
    df.index = pd.PeriodIndex(df.index, freq="Q")

    make_charts(df)

    sub = subperiod_table(df)
    sub.to_csv(RESULTS / "taylor_rule_subperiods.csv", index=False)

    ex_zlb = df[~df["zlb"]]
    last = df.iloc[-1]
    stats = {
        "sample": f"{df.index[0]} to {df.index[-1]}",
        "quarters": int(len(df)),
        "correlation_actual_vs_rule": round(float(df["actual"].corr(df["rule"])), 3),
        "rmse_all": round(rmse(df["deviation"]), 2),
        "rmse_excluding_zlb": round(rmse(ex_zlb["deviation"]), 2),
        "mean_deviation_all": round(float(df["deviation"].mean()), 2),
        "latest_quarter": str(df.index[-1]),
        "latest_actual": round(float(last["actual"]), 2),
        "latest_rule": round(float(last["rule"]), 2),
        "latest_inflation": round(float(last["inflation"]), 2),
        "latest_output_gap": round(float(last["output_gap"]), 2),
    }
    (RESULTS / "taylor_rule_summary.json").write_text(json.dumps(stats, indent=2))

    print("\n=== Taylor rule ===")
    for k, v in stats.items():
        print(f"  {k}: {v}")
    print("\n", sub.to_string(index=False))


if __name__ == "__main__":
    main()
