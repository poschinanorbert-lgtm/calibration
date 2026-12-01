# PLAN_v2 — evidence-ranked rule search (DRAFT, ALL ITEMS PROPOSAL; NOT frozen, NOT run) — t118u, 2026-12-01

Principle (AGENT_RULES.md s4): no rule is chosen by fame. Every candidate enters one pre-registered family and is ranked
only by measured post-publication, out-of-sample, cost-adjusted evidence with family-wise error control.
Pre-freeze rule stays in force: nothing below has been computed; only headers/dates of the data were read.

## 1. Candidate universe (whole family, fixed before any value is read)
| Block | Source (pinned) | Count | Notes |
|---|---|---|---|
| A. Published cross-sectional predictors | Chen-Zimmermann OSAP release 2026.10: SignalDoc.csv (331 rows), PredictorPortsFull / PredictorLSretWide (m01/data_pin_t116u.json) | all predictors in SignalDoc (predictor/placebo split from column Cat.Signal: UNVERIFIED count, not yet read) | long-short portfolio returns built by CZ from CRSP; licence CC-BY-4.0 |
| B. Factor rules | Ken French files pinned in m01/kf_pinning.json (FF3/FF5, MOM, 48/49 industries, prior 12-2 deciles) | fixed list in spec | timing / industry rules |
| C. Macro timing rules | FRED 14 series pinned (m01/data_pin_t116u.json); ALFRED vintages via m01/fred_api.py | fixed list in spec | must use ALFRED as-of values (real-time) to avoid revision look-ahead |
| D. Combinations of A | section 4 | fixed list | built only from predictors published before the evaluation window |
Placebos (OSAP PlaceboPortsFull) are NOT candidates; they are the calibration null (section 5).

## 2. Selection rule = post-publication out-of-sample evidence only
- For each CZ predictor, the evaluation window starts after its publication year (SignalDoc column 'Year').
  Source for decay: McLean & Pontiff (2016, JF 71(1)) report lower returns out-of-sample and post-publication
  (verbatim abstract not fetched: UNVERIFIED wording). Chen & Velikov (2023, JFQA 58(3) 968-1004) evaluate
  combinations only on anomalies "published in 2005 or earlier" so that "our post-2005 results do not inherit
  look-ahead bias from the original studies" (sec. V.A, p.988;
  https://www.cambridge.org/core/services/aop-cambridge-core/content/view/945133D5A3ECEEAF466AEE91551FD225/S0022109022000874a.pdf).
- In-sample (pre-publication) returns are never used to rank. Held-out partitions (validation/final_confirm) stay untouched
  until their own sign-off.

## 3. Statistics (library-first)
- Single comparison vs benchmark: Ledoit-Wolf studentized circular block bootstrap, Michael Wolf's own code (BSD-2) ported in
  m01/lw_sharpe.py, verified vs R (DR-M0.1 s12); size calibrated <= 0.064 on 42 synthetic cells (m01/calib_t116u_out).
- Family-wise control across ALL candidates: Romano-Wolf StepM via arch.bootstrap.StepM ("StepM multiple comparison
  procedure of Romano and Wolf" ... "The size controls the Family Wise Error Rate (FWER)"; ref. Romano & Wolf (2005),
  Econometrica 73(4) 1237-1282; https://arch.readthedocs.io/en/stable/multiple-comparison/generated/arch.bootstrap.StepM.html),
  plus Hansen SPA (arch.bootstrap.SPA) as a cross-check. Wolf's README names boot.stats.sharpe as the ingredient for
  Romano-Wolf stepdown on Sharpe differences (Romano & Wolf 2016, Stat. Prob. Letters 113:38-40).
- SESOI / verdict precedence / action mapping: as approved in decisions/DR-M0.1.md s2-s4, s9.

## 4. Combination methods (from the literature; portfolio-level adaptations flagged)
Chen & Velikov (2023) sec. V.B, p.989-990 (verbatim): "We examine four ways of fitting equation (13): 1. Fama–Macbeth
regressions ... 2. Weighted Average Rank ... the weight for anomaly j is the mean gross long-short return from sorting on
anomaly j over the past 120 months of data ... 3. Instrumented Principle Component Analysis (IPCA) ... 4. LASSO regression".
Result (abstract, verbatim): "Several methods for combining anomalies net around 20 bps."
Feasibility here: methods 1-4 need STOCK-level returns (CRSP via WRDS = paid subscription: not available). Portfolio-level
adaptations we can run on CZ long-short returns:
- C1 Equal-weight composite of all eligible LS portfolios (1/N).
- C2 Past-performance-weighted composite: weights = trailing 120-month mean LS return (portfolio analogue of CV method 2;
  OUR ADAPTATION, flagged).
- C3 Factor momentum (Ehsani & Linnainmaa 2022, JF 77(3), verbatim: "Most factors are positively autocorrelated: the
  average factor earns a monthly return of six basis points following a year of losses and 51 basis points following a
  positive year." https://ideas.repec.org/a/bla/jfinan/v77y2022i3p1877-1919.html): hold LS portfolios with positive
  trailing 12-month return.
- Eligibility for every combination: predictor published before the start of the evaluation window (CV rule above).
- Stock-level rank-average (CV method 2 exactly) is possible only if stock-level returns become available: REPORT, not planned.

## 5. Placebo calibration
Run the full pipeline (section 2-4, same code, same seeds) on OSAP PlaceboPortsFull. Pre-registered pass condition:
share of placebos "selected" by StepM <= nominal FWER (0.05) within binomial error. If it fails, the pipeline is not used.

## 6. Cost model (literature)
- Chen & Velikov (2023) measure costs as the effective half spread paid on each entry and exit (sec. II.B, verbatim:
  "each time a position is entered or exited, we assume the effective half spread is paid"); abstract: "the average
  anomaly's expected return is a measly 4 bps per month. The strongest anomalies net, at best, 10 bps after controlling
  for data mining." Footnote 3: "short-sale costs average roughly 10–20 basis points per month (Cohen, Diether, and Malloy
  (2007), Drechsler and Drechsler (2016))".
- Their low-frequency spread data: https://sites.google.com/site/chenandrewy/ (free download: UNVERIFIED, not tested).
  Their replication code https://github.com/velikov-mihail/Chen-Velikov has NO licence (GitHub API: license null) ->
  may not be copied; data use only.
- Applying half-spreads needs stock-level turnover, which portfolio returns do not contain. PROPOSAL: (a) primary = report
  gross and net-of-haircut results with haircuts taken from CV's published per-anomaly cost estimates if downloadable
  (UNVERIFIED availability); (b) conservative sensitivity: subtract 10-20 bps/month short-leg cost (CV fn. 3).
- Our own 1x cost (10 bps per unit turnover, m01/config.py) stays for timing rules on index/factor returns.

## 7. Delisting returns in CZ data (verbatim, OpenSourceAP/CrossSection Docs/CRSP-v2-Migration.md lines 134-142,
https://github.com/OpenSourceAP/CrossSection/blob/master/Docs/CRSP-v2-Migration.md)
"- Delisting returns: `ret` is native `mthret`, which includes the delisting return for `mthdelflg` A, P and V. The legacy
portfolio code compounded `msf.ret` with `msedelist.dlret` and imputed −35% (NYSE/AMEX) or −55% (NASDAQ) for
performance-related delistings (codes 500, 520–584) without a delisting return. Neither step is applied now, matching
`Signals/`. Months with `mthdelflg` G or M have no delisting return in CIZ and none is imputed.
- Mid-month delistings: `mthret` is missing when there is no month-end price, so these months drop out of `crspmret` as
they did in v1 when `msf.ret` was missing; in v1 the delisting return could still enter through `dlret`."
Implication (PROPOSAL): residual survivorship bias from G/M-flag and mid-month delistings is possible; quantify later from
CZ docs only; licence of CZ code is GPL-2.0 (GitHub API) -> run/read only, never copy into our code; CZ data CC-BY-4.0.

## 8. Order of work (each step needs owner go)
1. Freeze this plan as spec v2 (external hash) after sign-off. 2. Placebo calibration (section 5). 3. Unfreeze train
partition only; run family on train. 4. Validation / final_confirm only after their own sign-offs.
