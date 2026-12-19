Taylor rule and FOMC event study

Question: How closely does a standard Taylor rule track the Fed's actual policy rate, and does the gap between the rule and the actual rate, or the market's reaction to FOMC decisions, contain anything tradable in Treasury yields?

Headline result: The rule tracks the policy rate only loosely (correlation 0.54, RMSE 1.87 pp excluding the zero lower bound). FOMC decision days are measurably more volatile for the 2-year yield than other days (5.3 bp vs 3.4 bp, bootstrap p < 0.001), but my surprise proxy is too noisy to show that surprises matter (slope p = 0.71). A trading signal built from the rule's gap shows no statistically significant edge after costs (permutation p = 0.135), and I report it as a negative result.

Method
Part 1: Taylor rule (src/taylor_rule.py)

Quarterly, 1990Q1 to 2026Q3:

rule = r* + inflation + 0.5 x (inflation - 2) + 0.5 x output gap
Inflation is core PCE, year on year, computed from the quarterly average of the monthly price index.
The output gap is 100 x ln(real GDP / CBO potential GDP).
r* = 1.0%. Taylor's original rule used 2.0%, which reflected the real growth rate and neutral-rate estimates of the 1980s and 1990s. Most estimates of the neutral real rate fell after 2008, so 2.0% would overstate it for most of the sample. I chose 1.0% as a middle value and held it fixed so I am not tuning it to fit the data. The cost is that a fixed r* cannot follow the neutral rate as it moved (see "Where the model fails"). Because r* enters the rule additively, changing it shifts every deviation by the same amount: r* = 2.0 raises the rule by 1 pp and r* = 0.5 lowers it by 0.5 pp.
The actual rate is the quarterly average effective fed funds rate.
The 2% inflation target and the 0.5 weights on the inflation gap and the output gap are the coefficients from Taylor's 1993 rule. I use them unchanged and do not fit them, so the rule stays a fixed benchmark rather than something tuned to the data. The 2% target matches the Fed's stated goal for PCE inflation.
This part is a descriptive, in-sample comparison.
Part 2: Event study (src/event_study.py)

Sample: 95 scheduled meetings from January 2015 to December 2026 [CONFIRM: first and last dates in data/external/fomc_dates.csv]. Only meetings marked as scheduled are used, so the emergency cuts of March 2020 are excluded.

For each scheduled FOMC meeting, the 2-year and 10-year yield change from the close of the trading day before to the close of the decision day (decisions come out at 2pm, so the daily close captures them).

Surprise proxy: the change in the target rate, minus a "market hint" equal to the 3-month bill yield minus the effective fed funds rate on the day before. Meetings with a proxy of 15 bp or more in absolute value are labelled "surprise" (20 meetings); the other 75 are "expected".
Tests: Welch t-test on the absolute 2-year move (surprise vs expected), OLS of the 2-year change on the proxy with robust standard errors, and a bootstrap placebo comparing meeting days with all other days (10,000 resamples).
Part 3: Signal test (src/signal_test.py)

The hypothesis was written down before looking at results: if the rule says the policy rate should be higher than it is, short-end yields drift up around the meeting.

Position is +1 (yields up) if rule minus actual is above X, -1 if below -X, and 0 otherwise. The rule value is floored at zero.
Each quarter's rule value is only used from 45 days after the quarter ends, so the signal does not use GDP before it could have been published.
Entry at the close the day before the meeting, exit at the close five trading days after the meeting day. The outcome is therefore the yield change over six trading days of closes, even though the code labels it "5d". P&L is position x the change in the 2-year yield, minus 0.5 bp per trade.
X is picked from {0, 0.25, 0.5, 0.75, 1.0} pp as the value with the best mean net P&L per trade in the training period (before 2021-01-01), then frozen for the test period.
The permutation test shuffles the yield changes 10,000 times while keeping positions fixed, and reports the share of shuffles with a mean net P&L at least as high as the observed one (one-sided).
Data

All data come from FRED (Federal Reserve Bank of St. Louis): core PCE price index (PCEPILFE) for inflation; real GDP (GDPC1) and CBO potential GDP (GDPPOT) for the output gap; the effective fed funds rate (FEDFUNDS, DFF) and the target upper bound (DFEDTARU) for the policy rate; and the 2-year, 10-year and 3-month Treasury yields (DGS2, DGS10, DGS3MO). The nine series are listed in src/config.py, downloaded from FRED's public CSV endpoint (no API key needed) and cached in data/raw/ so results reproduce exactly. FOMC meeting dates are in data/external/fomc_dates.csv. [CONFIRM: dates checked against federalreserve.gov, and that each date is the decision day, i.e. the second day of the meeting.]

How to run
pip install -r requirements.txt
python src/run_all.py

Results are written to results/ and charts to results/charts/. To re-download the data, run python src/get_data.py --refresh. FRED revises GDP, potential GDP and PCE, so refreshed numbers will differ slightly from the ones below.

Repository layout
src/: config.py (all settings), get_data.py, taylor_rule.py, event_study.py, signal_test.py, run_all.py
data/: raw FRED downloads and external inputs
results/: summary files, CSVs and charts/
memo/: one-page policy memo (january_2027_fomc_memo.md)
Results
1. Taylor rule vs the actual rate (1990Q1 to 2026Q3, 147 quarters)

Taylor rule vs actual fed funds rate

Measure	Value
Correlation, actual vs rule	0.54
RMSE, all quarters	2.10 pp
RMSE, excluding the zero-lower-bound period	1.87 pp
Mean deviation (actual minus rule)	-0.2 pp

The rule gets the broad direction of policy right, but a typical quarter misses by about two percentage points. Both series are persistent, so the correlation flatters the rule as a guide to what the Fed should do in real time. Per-period averages and RMSEs are in results/taylor_rule_subperiods.csv.

Latest quarter (2026Q3): core PCE inflation 3.06%, output gap 1.9%, rule 5.54% vs an actual quarterly average of 3.67%. The 1.87 pp gap is almost exactly one RMSE, so it is large but not unusual by the rule's own track record. The Fed has since raised the target range to 4.00-4.25% (December 9, 2026, per the Fed's statement of that date), so the live gap is smaller than the 2026Q3 figure.

Taylor rule vs actual rate by subperiod (r* = 1.0%)

Period	Quarters	Avg actual	Avg rule	Mean deviation	RMSE
1990-99	40	5.15	3.64	+1.50	1.91
2000-02	12	3.93	2.54	+1.39	1.83
2003-05	12	1.90	2.79	-0.89	1.10
2006-07	8	4.99	4.08	+0.91	1.00
2008-15	32	0.35	1.02	-0.66	1.09
2016-19	16	1.35	2.44	-1.10	1.17
2020-21	8	0.23	2.97	-2.74	4.36
2022 onwards	19	3.96	6.21	-2.25	3.44

Mean deviation is actual minus rule (positive means the Fed was tighter than the rule). All values are in % per year except the quarter counts.

How much the answer depends on r and the output-gap weight.* The chart below re-draws the rule with r* = 0.5, 1.0 (baseline) and 2.0 (Taylor's original), and with a weight of 1.0 on the output gap (Taylor's 1999 variant), against the actual rate.

Sensitivity of the rule to its assumptions

Where the model fails

1990s: the actual rate averaged 5.15% against a rule of 3.64% (mean deviation +1.5 pp, RMSE 1.91), and the gap peaked at roughly 3 pp in the late 1990s. Using Taylor's original r* = 2.0 raises the rule by 1 pp and cuts the mean deviation to about +0.5 pp, so the choice of r* explains most of this miss but not all of it. Explanation (draft): two things likely combine. First, the neutral rate was probably higher in the 1990s than my fixed 1.0%, since the 2.0% value in Taylor's original rule was calibrated on that period. Second, the Fed was still bringing inflation down from the 1980s and had no published 2% target (it announced one in 2012), so it probably leaned harder against inflation than a rule with a 2% target and equal weights implies. Output-gap measurement error in real time is not a likely cause here, because I use current-vintage GDP and CBO potential, not what policymakers saw at the time.
2016-19: the actual rate averaged 1.35% against a rule of 2.44% (mean deviation -1.1 pp, RMSE 1.17). This is part of a longer stretch (roughly 2011-2019) in which the Fed was looser than the rule, so it is a persistent miss rather than a one-off episode. Explanation (draft): the most likely cause is that the true neutral rate was below my fixed 1.0%, which makes the rule too high by construction. Gradual normalisation after the zero lower bound and inflation running at or below target in this period probably added to it, since the Fed had little reason to hurry.
2020-22: the largest misses. The mean deviation was -2.74 pp in 2020-21 (RMSE 4.36) and -2.25 pp from 2022 onwards (RMSE 3.44), with a peak gap of about 8.7 pp in early 2022. This fits the zero lower bound and the pandemic-era inflation surge that the Fed initially treated as transitory.
Zero lower bound: the rule can go negative while the policy rate cannot, so I report RMSE with and without those quarters (2.10 vs 1.87 pp).
2. FOMC event study (95 scheduled meetings, 2-year Treasury yield)

Size of the 2-year yield reaction, expected vs surprise decisions 2-year yield reaction vs surprise proxy

Test	Result
Mean abs. 2y move, surprise meetings (n=20) vs expected (n=75), Welch t-test	6.8 bp vs 4.9 bp, t = 1.44, p = 0.161
Regression of 2y change on surprise	slope 0.026 (se 0.069), p = 0.708, R^2 = 0.002
Placebo: abs. 2y move on meeting days vs other days	5.3 bp vs 3.4 bp, bootstrap p < 0.001
Mean 2y change on decision days (n=95), t-test vs zero	-1.3 bp, t = -1.72, p = 0.088
Mean 10y change on decision days (n=95), t-test vs zero	-1.6 bp, t = -2.89, p = 0.005
Meeting days are more volatile. The placebo shows the event window picks up real information.
Spread. The standard deviation of the 2-year change on decision days is 7.3 bp (95 meetings; surprise meetings 8.7 bp, expected meetings 6.9 bp), against a mean of -1.3 bp, so the average reaction is small relative to the day-to-day spread.
I cannot show that surprises matter. Surprise meetings moved yields about 2 bp more on average, but with only 20 of them the difference is not statistically distinguishable from zero. The regression slope is indistinguishable from zero and explains almost none of the variation.
The null is weak evidence. The proxy compares a 3-month bill yield, which spans several future meetings, with the target change at a single meeting. In a fast hiking cycle that mismatch can push the proxy negative even when the Fed delivers what markets expect, so the proxy may be measuring the slope of the expected path rather than a surprise. The data show this: 16 of the 20 "surprise" meetings fall in 2022-24 (11) and 2026 (5), all with a negative proxy of -15 to -40 bp and a market hint of 15 to 115 bp. The December 9, 2026 hike, which was widely expected going in, is labelled a surprise (-23 bp). The "surprise" group is therefore mostly a high-rate, hiking-cycle regime rather than a set of unexpected decisions, so the comparison is confounded with the regime. The bill yield is quoted on a 365-day basis and fed funds on a 360-day basis, which likely adds a level bias of its own. A proper surprise series (e.g. Bauer-Swanson, dropped into data/external/mp_surprises.csv) would be a fairer test.
3. Does the rule gap predict yield changes? (train/test split)

Cumulative net P&L of the Taylor-gap signal

Sample	Spearman (rule gap vs 5-day 2y change)
Train, pre-2021 (n=47)	0.036 (p = 0.808)
Test (n=48)	0.302 (p = 0.037)

No relationship in-sample, a modest one out-of-sample. I would not read much into this: the in-sample correlation is essentially zero, 48 observations is small, a p-value of 0.037 from a single split is fragile, and it would not survive the multiple-testing correction below (0.037 is far above 0.005).

The chosen threshold is at the edge of the grid. X = 1.0 pp is the largest value I searched, so a better value may lie beyond it. Even at the chosen threshold the signal did not make money in-sample: it traded 26 of 47 training meetings with a 38.5% hit rate, a mean net P&L of -1.65 bp per trade (t = -1.12) and a total of -43.0 bp.
No statistically significant edge in the test. On the test sample, always long yields lost 1.98 bp per meeting and always short earned 0.98 bp per meeting (net of costs), which implies 2-year yields fell by about 1.5 bp per meeting window on average. That drift hurts a mostly-long-yields book. The permutation test shuffles outcomes and so controls for it: the observed mean net P&L beat about 86% of shuffles (one-sided p = 0.135), which is not significant at conventional levels.
The test result in numbers. The signal traded 33 of 48 meetings with a 57.6% hit rate, but the mean net P&L was -0.32 bp per trade (t = -0.12), the total was -10.5 bp, the annualised Sharpe ratio was -0.05 and the maximum drawdown was 76 bp. Wins were more frequent than losses but smaller on average than the losses (standard deviation of 15 bp per trade). The gains came from the 2022 hiking cycle (about +55 bp by mid-2022), which was then given back.
Multiple testing. The pipeline reports about ten hypothesis tests (seven in the event study, three in the signal test). A Bonferroni threshold would be 0.05 / 10 = 0.005. The 10-year result (a mean 10-year yield change of -1.6 bp on decision days, t = -2.89, p = 0.005 in results/event_study_table.csv) sits right at that threshold once rounded, and the test-sample Spearman result (p = 0.037) is well above it. I do not treat either as evidence. The 10-year result is also a statement about the average drift of yields on meeting days in this sample, not about surprises.
How much to trust it. Not as a trading strategy. The test result is indistinguishable from zero, the training result was negative, and the one profitable stretch (2022) was given back. The 0.5 bp round-trip cost is an assumption, and real costs would only make the result worse. The threshold was chosen on the training data, which is the only overfitting risk the split controls for. I did not try other horizons or signals, so the result is not the product of a wide search, but it is a single split with few trades.
Limitations
Small samples: 95 meetings, split into 47 and 48, with 26 and 33 trades respectively. The P&L results are very noisy (a test standard deviation of 15 bp per trade against a mean of -0.32 bp).
Not real-time data: the data are current-vintage (revised) GDP, potential GDP and PCE, not real-time vintages. The 45-day lag handles publication timing but not later revisions, and CBO potential GDP is estimated with hindsight, so the signal test is not a true real-time test. The lag is applied in the signal test only, not in Part 1.
Crude surprise proxy (see above), and the event study uses only scheduled meetings.
Fixed r:* r* is held at 1.0% throughout, while estimates of the neutral rate have moved over the sample.
Different windows: Part 1 covers 1990Q1 to 2026Q3, while Parts 2 and 3 cover only the meetings in the event-study sample, so conclusions from one part should not be read across to the others.
FOMC dates: [CONFIRM once checked against federalreserve.gov.]
