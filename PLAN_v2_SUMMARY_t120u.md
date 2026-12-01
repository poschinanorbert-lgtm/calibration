PLAN_v2 summary for sign-off (t120u, DRAFT, nothing run, nothing frozen)
1. Universe: 212 Chen-Zimmermann predictors (SignalDoc 2026.10), Ken French factor rules, FRED/ALFRED timing rules, and 3 combinations. The 114 CZ placebos are the null, not candidates.
2. Sealing (FROZEN_SPEC v1.8 lines 68-70): train = outcomes <= 2020-12; validation 2021-01..2023-12 SEALED; final_confirm 2024-01..2025-11 SEALED (single spend).
3. A partition guard cuts every CZ/KF/FRED series at 2020-12 at load time; ALFRED also needs vintage date <= 2020-12-31. Unsealing needs a flag file AND an explicit argument (same design as kf_loader). Synthetic tests are written first.
4. Selection uses post-publication months only. Train = Jan(pub year + 1) .. 2020-12 (median 14 y, p25 11 y); the 2013-2020 window (8 y) is a pre-registered sensitivity.
5. Why: MDE (FROZEN_SPEC line 104) in Sharpe units = 0.75 at the median vs 0.99 for 2013-2020 only. The extra months are <= 2012 and sit in no sealed partition. Scope change vs v1.8 train dates: needs your OK.
6. Combinations use only predictors published <= 2005 and are tested 2006-2020 (Chen-Velikov JFQA 2023 rule; 102 predictors; MDE 0.72).
7. Tests: Ledoit-Wolf Sharpe test (Wolf's BSD-2 code, port matches R to 6e-15). Family-wise control with Romano-Wolf StepM (arch), Hansen SPA as cross-check.
8. Placebo gate: run the full pipeline on the 114 placebos on train; share selected must be <= 5% FWER, else STOP.
9. Combinations: equal-weight; weighted by trailing 120-month return (our portfolio version of CV's weighted rank); factor momentum (Ehsani-Linnainmaa JF 2022).
10. Costs: Chen-Velikov net-of-cost series, per-anomaly costs and turnover are NOT published anywhere free. Their spread data need WRDS (paid), so they are not used.
11. Free cost proxy K1 = turnover (rebuilt from OSAP signal ranks) x half of the OSAP Corwin-Schultz BidAskSpread (CC-BY-4.0). Its accuracy against CV is UNVERIFIED.
12. Also: OSAP liquidity-screened portfolios (size > NYSE 20th pct, price > 5), a 12-month holding version, and 10-20 bps/month short cost (CV fn. 3).
13. Benchmarks (CV abstract): average anomaly 4 bps/month net; best 10 bps; combinations about 20 bps.
14. Delisting: CZ uses CRSP v2 mthret, which includes delisting returns for flags A/P/V. Nothing is imputed for G/M flags or mid-month delistings, so some residual survivorship bias is possible.
15. Citation fix: Chen & Velikov 2023 is JFQA 58(3) 968-1004, doi 10.1017/S0022109022000874 (Crossref). "JF 78(2) 809-846" is wrong: those pages belong to two other papers.
16. Steps: 1 freeze; 2 guard + cost code on synthetic data; 3 placebo; 4 train; 5 freeze validation shortlist; 6 validation once; 7 final_confirm once; 8 static HTML report.
17. Report = one static HTML file built from frozen JSONs: ranked survivors, gross/net returns, drawdowns, plain-English buy/sell per signal. No server; Streamlit optional.
18. Licences: CZ data CC-BY-4.0. CZ code GPL-2.0 and CV code (no licence) are not copied. fredapi is Apache-2.0.
Sign-off needed on: items 4-5 (train window scope), 10-12 (cost proxy), 16 (step order).
