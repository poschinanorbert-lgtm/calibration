# FROZEN_SPEC_v2 — frozen copy of PLAN_v2.md at owner GO t123u (pt123u), 2026-12-01. Do not edit; any change = new version.

# PLAN_v2 — evidence-ranked rule search (APPROVED t123u; frozen copy = FROZEN_SPEC_v2.md, hash in FROZEN_SPEC_v2.sha256)
Revisions: t118u 2026-12-01 (first draft, commit 28203f5); t120u 2026-12-01 (partition sealing s1b, s2 window decision,
s6 cost-data verdict, citation check s9, deliverable + step order s8, commit 4699e89); t123u 2026-12-01 owner approval
(pt123u) -> s10 approved decisions + s11 frozen execution details for steps 2-3; FROZEN. Earlier 'PROPOSAL' labels in
s1-s9 are superseded by s10 where s10 speaks; everything else in s1-s9 is frozen as written.

Principle (AGENT_RULES.md s4): no rule is chosen by fame. Every candidate enters one pre-registered family and is ranked
only by measured post-publication, out-of-sample, cost-adjusted evidence with family-wise error control.
Pre-freeze rule stays in force: nothing below has been computed; only headers/dates/documentation were read.

## 1. Candidate universe (whole family, fixed before any value is read)
| Block | Source (pinned) | Count | Notes |
|---|---|---|---|
| A. Published cross-sectional predictors | Chen-Zimmermann OSAP release 2026.10: SignalDoc.csv, PredictorPortsFull / PredictorLSretWide (m01/data_pin_t116u.json) | 212 predictors (SignalDoc column Cat.Signal: 212 Predictor, 114 Placebo, 5 Drop; publication years 1973-2016, none after 2020) | LS returns built by CZ from CRSP; data licence CC-BY-4.0 (HF dataset card) |
| B. Factor rules | Ken French files pinned in m01/kf_pinning.json | fixed list in spec | timing / industry rules |
| C. Macro timing rules | FRED 14 series (m01/data_pin_t116u.json); ALFRED vintages via m01/fred_api.py (FRED_API_KEY) | fixed list in spec | real-time (as-of) values only |
| D. Combinations of A | section 4 | fixed list | inputs published before the evaluation window |
Placebos (114, OSAP PlaceboPortsFull) are NOT candidates; they are the calibration null (section 5).

## 1b. Partition sealing (t120u) — dates copied from FROZEN_SPEC.yaml v1.8 (sha256 28c72e21...) lines 65-71 and partitions.csv lines 2-4
| Partition | FROZEN_SPEC v1.8 (fundamentals_track) | Rule for CZ / KF / FRED / ALFRED data in PLAN_v2 |
|---|---|---|
| train_exploratory | decisions 2013-01-01..2019-12-31, outcomes <= 2020-12-31 (line 68) | every series truncated at 2020-12 (last return month 2020-12; ALFRED: vintage/realtime_start <= 2020-12-31) |
| validation_selection | decisions 2021-01-01..2022-12-31, outcomes <= 2023-12-31 (line 69) | SEALED: months 2021-01..2023-12 not loaded until step 6 |
| final_confirm_once_12m | decisions 2024-01-01..2024-11-30, outcomes <= 2025-11-30 (line 70) | SEALED: months 2024-01..2025-11 not loaded until step 7 (single spend) |
| (none) | - | months after 2025-11 (CZ data run to 2025-12 per openassetpricing.com/data): never used before live_forward |
Steps 3 (placebo) and 4 (train) — numbering of section 8 — load data ONLY through a partition guard.
PROPOSAL loader guard m01/partition_guard.py (modelled on m01/kf_loader.py lines 1-45: PreFreezeAccessError + flag + explicit arg):
- load_series(name, partition) reads partitions.csv, keeps rows with month <= outcome_end of the partition; for 'train'
  the cut is 2020-12 and is applied at read time (parquet filter on date), before any column other than date is touched.
- Any request with partition in {validation, final_confirm} raises SealedPartitionError unless decisions/UNSEAL_<partition>.flag
  exists with 'unseal_approved_by: <id>' AND unseal=True is passed (same two-key design as kf_loader.load_values).
- ALFRED: rows kept only if observation_date <= 2020-12-31 AND realtime_start <= 2020-12-31 (no later revision leaks).
- Every loaded frame is stamped (partition, max_date, sha256 of source file) into the run log.
Test idea (synthetic only, test_partition_guard.py): (1) synthetic parquet with months 2020-10..2021-03 -> train load
returns max 2020-12 and zero rows > 2020-12; (2) partition='validation' without flag -> SealedPartitionError; with flag but
unseal=False -> error; (3) ALFRED fixture: observation 2020-11 with vintages 2020-12-04 and 2021-01-08 -> only the
2020-12-04 value returned; (4) a grep-style test that no module outside partition_guard opens the raw CZ/KF/FRED files.

## 2. Selection rule = post-publication out-of-sample evidence only
- For each CZ predictor the evaluation sample starts in January of the year after its publication year (SignalDoc 'Year').
  Pre-publication returns are never used to rank. McLean & Pontiff (2016, JF 71(1)) document lower returns post-publication
  (their abstract wording: UNVERIFIED, SSRN/Wiley blocked our fetch).
- Combinations follow Chen & Velikov (2023, JFQA 58(3) 968-1004), p.988 (pdf p.21), verbatim: "We restrict our analysis to
  anomalies that were published in 2005 or earlier. This restriction reduces the number of anomalies from 204 to 103, but
  ensures that our post-2005 results do not inherit look-ahead bias from the original studies." In our SignalDoc 102 of the
  212 predictors have Year <= 2005.

### 2a. Train window decision (t120u; resolves the s2-vs-s1b conflict) — PROPOSAL
Option A: train = post-publication months inside 2013-01..2020-12 only (literal copy of v1.8 decision dates).
Option B: train = full post-publication history from Jan(Year+1) to 2020-12 (CZ series start as early as 1926;
          actual first month per signal = UNVERIFIED until a dates-only scan).
Sample length per predictor (upper bound from SignalDoc Year; computed from metadata only):
| | min | p25 | median | p75 | max | predictors < 60 months |
|---|---|---|---|---|---|---|
| A | 48 m | 96 m | 96 m | 96 m | 96 m | 4 |
| B | 48 m | 132 m | 168 m | 228 m | 564 m | 4 |
Power (our registered MDE logic, FROZEN_SPEC.yaml line 104: MDE = 2.8 * sigma_annual / sqrt(T_years)); in Sharpe units
MDE = 2.8/sqrt(T_years): A -> 0.99 for the typical predictor (8 y); B -> 0.75 at the median (14 y), 0.84 at p25 (11 y).
Combinations: CV rule (eligible = Year <= 2005, OOS 2006-01..2020-12 = 180 m) -> MDE 0.72; under A (eligible Year <= 2012,
191 predictors, 96 m) -> 0.99.
RECOMMENDATION: Option B as the primary train sample, with Option A (2013-01..2020-12) reported as a pre-registered
'sensitivity' sub-period exactly as FROZEN_SPEC line 23 (t) already does for 2017-2019. Evidence: (i) A has 18-32% higher
MDE than B (0.99 vs 0.84 at p25, 0.75 at median) for the same family; (ii) the published designs we follow use the full post-publication / post-2005
history (McLean-Pontiff design, UNVERIFIED wording; CV p.988 quote above); (iii) sealing is unaffected: B adds only months
<= 2012, which belong to no sealed partition (partitions.csv lines 2-4). Known cost: B mixes older regimes; decay continues
after publication (McLean-Pontiff), so a B-pass that fails in sub-period A is labelled 'decaying'.
NOTE: B departs from the literal v1.8 train dates (which were written for the 10-K stock rules); this is a scope change that
needs owner sign-off at freeze. Validation/final_confirm dates are unchanged.

## 3. Statistics (library-first)
- Single comparison vs benchmark: Ledoit-Wolf studentized circular block bootstrap, Michael Wolf's code (BSD-2) ported in
  m01/lw_sharpe.py, verified vs R (DR-M0.1 s12); size 0.023-0.064 on 42 synthetic cells (m01/calib_t116u_out).
- Family-wise control across ALL candidates: Romano-Wolf StepM via arch.bootstrap.StepM ("StepM multiple comparison
  procedure of Romano and Wolf" ... "The size controls the Family Wise Error Rate (FWER)"; Romano & Wolf (2005),
  Econometrica 73(4) 1237-1282; https://arch.readthedocs.io/en/stable/multiple-comparison/generated/arch.bootstrap.StepM.html),
  Hansen SPA (arch.bootstrap.SPA) as cross-check.
- SESOI / verdict precedence / action mapping: decisions/DR-M0.1.md s2-s4, s9.

## 4. Combination methods (portfolio-level adaptations flagged)
Chen & Velikov (2023) p.989-990 fit four methods (Fama-MacBeth, Weighted Average Rank, IPCA, LASSO) on stock-level data;
abstract, verbatim: "Several methods for combining anomalies net around 20 bps." Stock-level CRSP = WRDS subscription: not
available. Portfolio-level methods we can run on CZ long-short returns:
- C1 equal-weight composite (1/N) of eligible LS portfolios;
- C2 composite weighted by trailing 120-month mean LS return (portfolio analogue of CV method 2; OUR ADAPTATION, flagged);
- C3 factor momentum, Ehsani & Linnainmaa (2022, JF 77(3)), verbatim: "the average factor earns a monthly return of six basis
  points following a year of losses and 51 basis points following a positive year." -> hold LS portfolios with positive
  trailing 12-month return.

## 5. Placebo calibration
Full pipeline (s2-s4, same code and seeds, same partition guard, train only) on OSAP PlaceboPortsFull (114 placebos).
Pass condition (pre-registered): share selected by StepM <= 0.05 within binomial error; else STOP.

## 6. Cost model — verified data availability (t120u)
What exists, checked 2026-12-01:
| Item | Exists free, no signup? | Evidence |
|---|---|---|
| Net-of-cost LS returns per anomaly (CV or OSAP) | NO | OSAP 2026.10 file list (HF API tree, 67 entries) has none; portfolio files have columns signalname, port, date, ret, signallag, Nlong, Nshort only (parquet schemas, PredictorPortsFull + LiqScreen file) |
| Per-anomaly turnover | NO | same schemas; no turnover file in the release |
| Per-anomaly cost estimates (CV) | NO downloadable file | CV paper reports aggregates (Tables 2-7); no per-anomaly table or data file found; github.com/velikov-mihail/Chen-Velikov has no licence and needs hf_monthly.csv |
| CV high-frequency effective spreads (TAQ/ISSM, 1983-2020) | NO (needs WRDS = paid subscription) | github.com/chenandrewy/hf-spreads-all README: "upload to wrds server, run qsub main.sh"; licence: none |
| CV combined low-frequency spread | NOT FOUND | paper p.971 says "We make our combined low-frequency measure available at https://sites.google.com/site/chenandrewy/"; that site's Data page (fetched 2026-12-01) lists no spread file |
| AssayingAnomalies toolkit (Novy-Marx & Velikov) | code MIT, but needs WRDS subscription | README: "You need a WRDS subscription." |
| Firm-level Corwin-Schultz spread (OSAP predictor BidAskSpread) | YES, CC-BY-4.0, no signup | Firm Level Characteristics/Predictors.parquet has columns permno, yyyymm, ..., BidAskSpread (schema only read); SignalDoc: "Effective bid ask spread based on Corwin-Schulz scaled by stock price" (CV's 'HL' proxy family, paper Appendix B) |
| Liquidity-screened LS portfolios | YES, CC-BY-4.0 | Portfolios/Full Sets Alt/PredictorAltPorts_LiqScreen_{ME_gt_NYSE20pct, NYSEonly, Price_gt_5, VWforce}; OSAP Release Notes 2026.10 lines 108-109 |
| Holding-period variants (lower turnover) | YES | PredictorAltPorts_HoldPer_{1,3,6,12} |
Verdict: Gemini's request ("use CV's net-of-cost return series / turnover x half-spread series from OSAP") cannot be met:
no such series is published; the measured-cost inputs CV used require WRDS (paid) -> REPORTED, not pursued.
Cost model PROPOSAL (all free):
- K1 primary: estimated cost_t = turnover_t x half-spread_t per anomaly, where turnover = monthly change in extreme-portfolio
  membership rebuilt from Predictors.parquet ranks (OSAP signals; CZ breakpoints per SignalDoc 'LS Quantile') and half-spread
  = 0.5 x BidAskSpread of traded stocks (CV method: "each time a position is entered or exited, we assume the effective half
  spread is paid", p.973). Limitation: no CRSP price/size/exchange filters ("downloadable predictors do not include size,
  price", Release Notes line 73), so equal-weight approximation; accuracy vs CV = UNVERIFIED.
- K2 implementability screen: re-run on LiqScreen_ME_gt_NYSE20pct (CV also drop stocks below the 20th market-cap percentile,
  p.988-989) and HoldPer_12.
- K3 short-sale cost: 10-20 bps/month on the short leg (CV fn.3, quoting Cohen-Diether-Malloy 2007, Drechsler-Drechsler 2016).
- Benchmarks to compare against (CV abstract): average anomaly 4 bps/month net; strongest 10 bps; combinations ~20 bps.
- Our 1x cost (10 bps per unit turnover, m01/config.py) stays for timing rules on index/factor returns.

## 7. Delisting returns in CZ data (verbatim, OpenSourceAP/CrossSection Docs/CRSP-v2-Migration.md lines 134-139,
https://github.com/OpenSourceAP/CrossSection/blob/master/Docs/CRSP-v2-Migration.md)
"Delisting returns: `ret` is native `mthret`, which includes the delisting return for `mthdelflg` A, P and V. The legacy
portfolio code compounded `msf.ret` with `msedelist.dlret` and imputed −35% (NYSE/AMEX) or −55% (NASDAQ) for
performance-related delistings (codes 500, 520–584) without a delisting return. Neither step is applied now, matching
`Signals/`. Months with `mthdelflg` G or M have no delisting return in CIZ and none is imputed."
"Mid-month delistings: `mthret` is missing when there is no month-end price, so these months drop out of `crspmret` as
they did in v1 when `msf.ret` was missing; in v1 the delisting return could still enter through `dlret`."
Implication (PROPOSAL): residual survivorship bias possible (G/M flags, mid-month delistings). CZ code GPL-2.0 -> run/read only.

## 8. Deliverable and full step order (t120u) — PROPOSAL
Final deliverable: a lightweight static HTML report (single file, generated by a Python script from the frozen output JSONs
and hashed; no server, no database). Local Streamlit viewer only as an optional extra on the same JSONs. Content: ranked table
of surviving strategies, gross and net-of-cost returns (K1-K3), drawdowns, verdict labels, and a plain-English line per signal
saying what it buys and sells (taken from SignalDoc LongDescription / Detailed Definition, CC-BY-4.0, cited).
Step order to the product (8 steps; each needs owner go):
1. Sign-off of this text; freeze PLAN_v2 as spec v2 (sha256 + external timestamp, as for v1.8).
2. Build + test partition_guard (s1b) and cost proxies K1 code on synthetic data only.
3. Placebo calibration on train (s5). STOP if it fails.
4. Train run of the full family (Option B + sensitivity A), verdicts labelled exploratory_only.
5. Pre-register the validation shortlist from train results (frozen list, hashed) before unsealing.
6. Validation 2021-01..2023-12: unseal once, run the shortlist only.
7. final_confirm 2024-01..2025-11: single spend on the survivors.
8. Static HTML report from frozen outputs (deliverable); then live_forward ledger.

## 9. Citation check (t120u)
Chen, A.Y. and M. Velikov, "Zeroing In on the Expected Returns of Anomalies", Journal of Financial and Quantitative Analysis
58(3), May 2023, pp. 968-1004, doi 10.1017/S0022109022000874 (online 2022-08-12). Verified via Crossref
https://api.crossref.org/works/10.1017/S0022109022000874 and the PDF title page. The claim "Journal of Finance 78(2), 809-846"
is WRONG: Crossref lists JF 78(2) pp. 795-833 = Aubry, Kraussl, Manso "Biased Auctioneers" (10.1111/jofi.13203) and
pp. 835-885 = Boyer, Nadauld, Vorkink "Discount-Rate Risk in Private Equity" (10.1111/jofi.13202); a Crossref bibliographic
search for the title returns only the JFQA DOI and the FEDS 2020-039 working paper.

## 10. APPROVED DECISIONS (owner GO t123u, pt123u; FROZEN)
D1 Train window = Option B: per predictor/placebo Jan(Year+1)..2020-12 (Year = SignalDoc 'Year'); the 2013-01..2020-12
   post-publication window (Option A) is a pre-registered sensitivity, reported, never gated.
D2 Costs: K1 = turnover from OSAP signal ranks x 0.5 x Corwin-Schultz BidAskSpread (s6); plus short-sale cost 10 and 20
   bps/month (both reported); plus the OSAP liquidity-screened portfolios (ME > NYSE 20th pct, Price > 5); K1 reported at
   BOTH 1x and 2x (K1 is an UNVERIFIED proxy).
D3 Combinations use only predictors with Year <= 2005, tested 2006-01..2020-12.
D4 Step order = s8 / summary item 16. Execution approved THROUGH STEP 3 (placebo gate) ONLY; then HALT for owner review.
D5 Sealing (s1b) unchanged: validation 2021-01..2023-12 and final_confirm 2024-01..2025-11 are not loaded.

## 11. FROZEN EXECUTION DETAILS FOR STEPS 2-3 (written before any placebo return is loaded)
Data: raw/ext/20261201/OSAP_PlaceboPortsFull.parquet (sha256 pinned in m01/data_pin_t116u.json, verified before the run),
  loaded ONLY via m01/partition_guard.py with partition='train' (cut at 2020-12-31). Portfolio 'LS' = the rule return.
  Universe = all 114 SignalDoc rows with Cat.Signal == 'Placebo'. Real predictor returns, KF and FRED values: not opened.
Window per placebo: Option B months with non-missing LS return; untestable if < 24 usable months (m01/config.py
  MIN_USABLE_MONTHS) -> counted as not selected; denominator stays 114.
Family test (GATE): arch 9.0.0 StepM(benchmark = 0 loss, models = -LS return), size 0.05, reps 2000, bootstrap
  'stationary', block_size None (arch default int(sqrt(T))), studentize True, seed 20261201 (m01/config.py BOOT_SEED).
  Panel = calendar months from the earliest window start to 2020-12; months outside a placebo's window are set to 0
  (zero loss differential). GLUE NOTE: arch needs a balanced panel; zero-filling keeps one joint block bootstrap over
  calendar time (preserves cross-correlation) and, with studentization, leaves each model's t-statistic approximately
  equal to its in-window t (mean and variance both scale by n/T).
Cross-check: arch SPA with the same inputs/settings; report lower/consistent/upper p-values (not gated).
Per-rule test (reported, not gated): the Ledoit-Wolf statistic needs two return series; the LS rule's benchmark (zero
  return) has zero variance, so Wolf's Sharpe-difference test is applied to the rule's two legs (top vs bottom portfolio,
  i.e. H0: Sharpe(long leg) = Sharpe(short leg)) with m01/lw_sharpe.bootstrap_sharpe, b = max(2, ceil(T^(1/3)))
  (m01/config.py BLOCK_RULE), M = 10,000, seed 20261201; plus the arch per-model SPA p-value of the LS mean.
GATE (pre-registered): PASS iff #placebos selected by StepM (Option B, gross) <= 10 of 114, where 10 = 0.95-quantile of
  Binomial(114, 0.05) (P(X <= 10) = 0.972; scipy.stats.binom). Else FAIL -> STOP.
Sensitivity (reported, not gated): same pipeline on Option A windows (2013-01..2020-12 post-publication).
Costs at the gate: NOT applied. s5 runs s2-s4 only; costs can only lower returns and therefore selections, so the gross
  gate is the conservative test of false selections. K1 1x/2x and short-cost variants start at step 4 on candidates.
Outputs: m01/placebo_v2_out/*.json (counts, per-placebo window length, t, p; no real predictor values).
