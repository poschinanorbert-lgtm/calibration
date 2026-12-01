# t116u — expert sources, tools, data (FIND/PORT LAW). Fetched 2026-12-01 10:37-11:00 Europe/Bucharest.

## A. Expert answers
A1. Original-sample SE for the Sharpe-difference test: prewhitened kernel HAC, NOT a block estimator.
- Ledoit & Wolf (2008) WP 320, p.8 (PDF 9), sec. 3.2.2: "The standard error s(Delta-hat) is computed as in (5). The
  estimator Psi-hat is obtained via kernel estimation; in particular we propose the prewhitened QS kernel of Andrews
  and Monahan (1992)." Footnote 6: "We have found that the prewhitened Parzen kernel, which is defined analogously,
  yields very similar performance." https://www.econ.uzh.ch/apps/workingpapers/wp/iewwp320.pdf
- Michael Wolf's own current code (SharpeR.zip, README "September 2026"), bootstrap.sharpe.R:
  `d <- abs(Delta.hat - Delta.null) / compute.se.pw.sharpe(ret)` (prewhitened HAC for the original sample) while the
  bootstrap samples use the block estimator (boot.stats.sharpe.R: block sums / sqrt(b), `Psi.hat.star <- (T / (T - 4)) * Psi.hat.star`).
  README: "The HAC routines use the Parzen kernel. Both standard and prewhitened HAC inference are provided."
  https://www.econ.uzh.ch/en/people/faculty/wolf/publications.html (R code ZIP, sha256 09f3a2c0...; Matlab ZIP sha256 b78a934c...)
- Decision (from sources): use Wolf's code as-is -> m01/lw_sharpe.py (port). Our sr_boot.py is superseded (kept, not used).
  Differences of sr_boot vs Wolf found: block-estimator original SE (Wolf: prewhitened Parzen HAC, Andrews bandwidth
  2.6614(alpha T)^0.2, VAR(1) prewhitening with singular values capped at 0.97); no T/(T-4) factor; L = ceil(T/b)*b
  (Wolf: l = floor(T/b) blocks); population sd in Delta-hat (Wolf: R sd(), ddof 1); one-sided p (Wolf: two-sided
  symmetric |t| p-value, eq. 9).
- Licence: BSD 2-clause, "Copyright (c) 2026 Michael Wolf" (LICENSE.txt in both ZIPs) -> permissive, port allowed with notice.
- Note: Wolf's README lists default calibration grid "b.vec = c(1, 3, 6, 10)" but block.size.calibrate.sharpe.R has
  default `b.vec = c(1, 2, 4, 6, 8, 10)` (as observed in the files).

A2. Highly correlated pairs.
- LW2008 simulation uses only rho = 0.5: p.11 (PDF 12) "The within-pair correlation is chosen as rho = 0.5, which seems
  a reasonable number for many applications." Table 1 (journal version http://ledoit.net/jef_2008pdf.pdf): Boot-TS
  empirical size at 5% = 4.8-5.7 across six DGPs, T = 120, 5000 sims, M = 499.
- No expert simulation at rho = 0.9 found in this pass (NOT FOUND). Filled by our own synthetic test with the ported
  Wolf code (m01/calib_t116u.py, rho = 0.9 for iid/AR(1)/GARCH), see report table.
- Not covered anywhere yet: strategy vs buy-and-hold where the strategy is the benchmark times a 0/1 signal (equal SR
  under H0 but different marginal distributions). UNTESTED.

## B. Libraries (installed/pinned in requirements-venv.txt)
| Tool | What | Licence | Use here |
|---|---|---|---|
| Wolf SharpeR / SharpeMatlab | LW2008 reference code | BSD-2 | PORTED (m01/lw_sharpe.py), verified vs original R to <= 6.3e-15 (m01/wolf_ref_out) |
| arch 9.0.0 (K. Sheppard) | CircularBlockBootstrap, StationaryBootstrap, optimal_block_length (Politis-White 2004 + PPW 2009), SPA, StepM, MCS, kernel LRV | NCSA (BSD-type) | optimal_block_length used for the 'pw' block rule; SPA/StepM/MCS for later multi-rule testing |
| statsmodels 0.15.0 | HAC (sandwich_covariance), regressions | BSD-3 | available; not needed (Wolf's code covers HAC) |
| PeerPerformance (R, Ardia & Boudt) | LW Sharpe test, "Some internal functions where adapted from Michael Wolf MATLAB code" | GPL (CRAN; GPL not BSD-type) | not ported (licence); could be run as an extra R reference |
| pfnaibert/LW-SR-VAR (GitHub) | edits of Wolf's R code | none stated ("I own NONE of the rights") | not used |
| DSR/PBO: pypbo (esvhd) | PBO + DSR | AGPL-3.0 | not portable under FIND/PORT |
| DSR/PBO: DaruFinance/deflated-sharpe; 0scarito/deflated-alpha | DSR, PSR, MinTRL; PBO/CSCV | MIT (per GitHub, UNVERIFIED file read) | candidates; Bailey & Lopez de Prado formulas also public in their papers |
| mlfinlab (Hudson & Thames) | AFML tools | proprietary ("all rights reserved") | excluded |
| zipline-reloaded | backtest engine | Apache-2.0 | optional |
| bt (pmorissette) | backtest engine | MIT | optional |
| backtrader | backtest engine | GPL-3.0 | excluded from porting |
| vectorbt | backtest engine | Apache-2.0 + Commons Clause | usable, not freely sellable |
| pyfolio-reloaded / empyrical-reloaded (S. Jansen) | tear sheets / metrics | Apache-2.0 | optional |
| quantstats (ranaroussi) | metrics/reports | Apache-2.0 | optional |

## D. Data resources beyond Gemini's list
| Resource | What | Terms | Free DL | Signup | Downloaded |
|---|---|---|---|---|---|
| Open Source Asset Pricing (Chen & Zimmermann), release 2026.10 | 212 predictors: signal docs, long-short and decile portfolio returns (CRSP-built), placebos | CC-BY-4.0 (HF card); HF dataset not gated | yes | no | SignalDoc, PredictorLSretWide, PredictorPortsFull, PlaceboPortsFull, release notes |
| JKP Global Factor Data (jkpfactors.com) | 153 factors, 93 countries, monthly/daily | CC BY-NC 4.0 (non-commercial) | yes (public S3) | no for factors; stock-level needs WRDS subscription | USA all factors monthly vw_cap |
| Shiller online data | S&P price/div/earnings/CPI/CAPE since 1871 | public (no licence text checked: UNVERIFIED) | yes | no | ie_data.xls |
| Goyal-Welch(-Zafirov) predictors | equity-premium predictors, monthly/quarterly/annual to 2025 | academic data page (terms UNVERIFIED) | yes (Google Drive) | no | data up to 2025 xlsx |
| FRED / ALFRED | macro series; ALFRED vintages | FRED terms of use | fredgraph/alfredgraph CSV yes | API needs api_key (free registration) | 14 FRED series |
| AQR data sets | factor datasets (QMJ, VME, BAB, TSMOM, Century) | AQR terms (not read) | UNVERIFIED (download flow not tested) | UNVERIFIED | not downloaded |
| Damodaran Online | historical returns, ERP, valuation data | free (terms not read) | yes (HTTP 200 histretSP.xls probe) | no | not downloaded (not needed now) |

## E. "Combine many signals" — what the literature and Chen-Zimmermann offer
Sources (verbatim where marked):
- Chen & Zimmermann, FEDS 2021-037 abstract (verbatim): "We provide data and code that successfully reproduces nearly all
  crosssectional stock return predictors. Our 319 characteristics draw from previous meta-studies, but we differ by
  comparing our t-stats to the original papers' results. For the 161 characteristics that were clearly significant in
  the original papers, 98% of our long-short portfolios find t-stats above 1.96."
  https://www.federalreserve.gov/econres/feds/open-source-cross-sectional-asset-pricing.htm
- OSAP FAQ (verbatim): "In the signal files, yyyymm is an integer year-month, and you are able to trade on a signal by
  the end of that month." and "In the portfolio files, date is the last trading day of the month, and the return runs
  from the close on the last trading day of the previous month to the close on date." https://www.openassetpricing.com/faq/
- OSAP data page (verbatim): "CRSP data now come from CRSP v2 (CIZ format)"; "Most of the current data run through
  December 2025." https://www.openassetpricing.com/data/
- Ehsani & Linnainmaa (2022, JF 77(3)) abstract (verbatim): "Most factors are positively autocorrelated: the average
  factor earns a monthly return of six basis points following a year of losses and 51 basis points following a positive
  year." ... "Our results suggest that momentum is not a distinct risk factor—it times other factors."
  https://ideas.repec.org/a/bla/jfinan/v77y2022i3p1877-1919.html
- McLean & Pontiff (2016, JF 71(1) 5-32): 97 predictors; returns ~26% lower out-of-sample and ~58% lower
  post-publication (numbers from search summaries; verbatim abstract NOT fetched - SSRN/Wiley blocked: UNVERIFIED verbatim).
  https://doi.org/10.1111/jofi.12365
- Jensen, Kelly & Pedersen (2023, JF) "Is There a Replication Crisis in Finance?" - data licence file cites it; abstract
  not fetched (UNVERIFIED verbatim). https://doi.org/10.1111/jofi.13249

How we could use them (PROPOSAL, nothing run):
1. Survivorship: OSAP and JKP portfolio returns are built by the authors from CRSP/Compustat (incl. delisted firms, per
   their CRSP source) - we use their returns instead of our own single-stock universe, which sidesteps our delisted-data
   gap for Tier 2/3 (the CRSP-delisting treatment inside their code is UNVERIFIED by us).
2. Rules become portfolio-level time-series rules on published anomaly returns: e.g. factor momentum (Ehsani-Linnainmaa:
   hold anomaly LS portfolios with positive trailing 12-month return), equal-weight "all anomalies" composite, and
   post-publication-only windows (signal publication year in SignalDoc 'Year') to measure decay out of sample.
3. Multiple testing: 212 predictors x rules -> use arch StepM / SPA / MCS (free, NCSA) or Romano-Wolf stepdown
   (Wolf's README points to boot.stats.sharpe as the ingredient) instead of single tests; OSAP placebos
   (PlaceboPortsFull) give a built-in null distribution for calibration.
4. Pre-freeze rule applies: only headers/dates read so far; any use needs a frozen spec first (M1).
