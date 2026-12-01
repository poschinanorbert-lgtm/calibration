# t111u read-only diagnostics

## Step 2 - rule_09 / rule_10 leg counts (train, top B/M quintile among gate-pass rows with BE>0)

pass rows 80996, top-B/M rows 14272, formations 84, calendar months 95. Cohort K = stocks entering a leg at one formation; calendar K = positions summed over the up to 12 active cohorts (a stock can appear in several cohorts).

| arm | F missing in top B/M | cohort K_long min/med/p90/max | cohort K_short min/med/p90/max | cohorts K_short=0 | calendar K_long (95 m) | calendar K_short (95 m) | usable months rule_09 | usable months rule_10 | calendar K_long / K_short in rule_09 usable months |
|---|---|---|---|---|---|---|---|---|---|
| with_imputed_zero|raw | 9173 | 0 / 4 / 7.0 / 10 | 0 / 0 / 1.0 / 2 | 69 of 84 | 1 / 46 / 74.6 / 90 | 0 / 0 / 9.6 / 12 | 29 | 95 | 1 / 15 / 50.0 / 62 ; 1 / 6 / 11.0 / 12 |
| with_imputed_zero|asc842_adjusted | 9173 | 0 / 4 / 7.0 / 10 | 0 / 0 / 1.0 / 2 | 69 of 84 | 1 / 46 / 74.6 / 90 | 0 / 0 / 9.6 / 12 | 29 | 95 | 1 / 15 / 50.0 / 62 ; 1 / 6 / 11.0 / 12 |
| without_imputed_zero|raw | 9744 | 0 / 4 / 7.0 / 10 | 0 / 0 / 0.7 / 1 | 75 of 84 | 1 / 46 / 74.6 / 90 | 0 / 0 / 5.6 / 9 | 22 | 95 | 1 / 13.5 / 22.9 / 29 ; 1 / 5 / 8.0 / 9 |
| without_imputed_zero|asc842_adjusted | 9744 | 0 / 4 / 7.0 / 10 | 0 / 0 / 0.7 / 1 | 75 of 84 | 1 / 46 / 74.6 / 90 | 0 / 0 / 5.6 / 9 | 22 | 95 | 1 / 13.5 / 22.9 / 29 ; 1 / 5 / 8.0 / 9 |

## Step 3 - random-draw placebo sigma (train 2013-01..2020-11, 95 months, 200 draws per K)

Method: each formation: K random stocks (without replacement) from the base cohort; EW buy-and-hold, 10 bps in/out; long_only = CT(pick) - CT(base, no cost); long_short = CT(K long) - CT(K short, disjoint, costs added) - 50 bps/yr borrow; sigma = sample std (ddof=1) of the monthly series; seeds 5000 + 1000*K + draw

MDE_annual = 2.8 x sigma_m x sqrt(12) / sqrt(T/12); alpha 0.05 two-sided, power 0.80; iid best case.

| base | K | sigma_m long_only median (p10-p90) | sigma_m long_short median (p10-p90) | MDE LO T=95 | MDE LO T=29 | MDE LO T=22 | MDE LS T=95 | MDE LS T=29 | MDE LS T=22 | note |
|---|---|---|---|---|---|---|---|---|---|---|
| gated universe | 4 | 0.0189 (0.0155-0.0249) | 0.0268 (0.0224-0.0339) | 6.50% | 11.77% | 13.51% | 9.23% | 16.71% | 19.19% |  |
| gated universe | 10 | 0.0123 (0.0102-0.0160) | 0.0175 (0.0142-0.0225) | 4.23% | 7.65% | 8.79% | 6.03% | 10.91% | 12.52% |  |
| gated universe | 30 | 0.0074 (0.0062-0.0109) | 0.0105 (0.0086-0.0147) | 2.57% | 4.64% | 5.33% | 3.61% | 6.54% | 7.51% |  |
| gated universe | 100 | 0.0041 (0.0032-0.0062) | 0.0060 (0.0048-0.0147) | 1.41% | 2.55% | 2.93% | 2.09% | 3.77% | 4.33% |  |
| top B/M quintile | 4 | 0.0221 (0.0177-0.0306) | 0.0301 (0.0248-0.0408) | 7.62% | 13.80% | 15.84% | 10.38% | 18.79% | 21.57% |  |
| top B/M quintile | 10 | 0.0157 (0.0116-0.0222) | 0.0197 (0.0155-0.1503) | 5.40% | 9.77% | 11.21% | 6.79% | 12.29% | 14.12% |  |
| top B/M quintile | 30 | 0.0112 (0.0076-0.0524) | 0.0128 (0.0096-0.0680) | 3.86% | 6.99% | 8.02% | 4.40% | 7.97% | 9.15% |  |
| top B/M quintile | 100 | 0.0093 (0.0071-0.0118) | 0.0190 (0.0150-0.0241) | 3.22% | 5.83% | 6.69% | 6.54% | 11.84% | 13.59% | cohort size [131, 168.0, 200]; LS legs capped at half the cohort in 83 cohorts |

## Step 4a - coverage inside the gated universe (gate_panel status=pass), by formation year; signal-missing %% of rows that have a prior 10-K

| year | filer-months | distinct 10-Ks | F computable %% | no prior 10-K with that end | no comparative Assets instant | roa | cfo | droa | accrual | dlev | dcr | eq_offer | dgm | dturn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2013 | 9633 | 1637 | 30.4 | 333 | 239 | 0.7 | 0.5 | 11.5 | 0.7 | 47.9 | 13.5 | 13.2 | 44.8 | 30.5 |
| 2014 | 10589 | 1813 | 38.2 | 325 | 204 | 0.2 | 0.1 | 2.8 | 0.3 | 34.1 | 4.7 | 4.4 | 39.4 | 22.8 |
| 2015 | 11074 | 1893 | 40.8 | 393 | 173 | 0.7 | 0.6 | 2.3 | 0.9 | 28.9 | 4.5 | 4.4 | 39.4 | 22.0 |
| 2016 | 11283 | 1934 | 41.9 | 420 | 102 | 0.5 | 0.8 | 1.7 | 0.9 | 27.4 | 3.9 | 4.1 | 38.3 | 20.8 |
| 2017 | 12116 | 2075 | 42.3 | 427 | 147 | 0.4 | 0.5 | 1.3 | 0.6 | 28.2 | 3.6 | 3.6 | 38.0 | 20.9 |
| 2018 | 12939 | 2218 | 43.1 | 390 | 216 | 0.2 | 0.3 | 1.3 | 0.4 | 27.4 | 3.5 | 3.8 | 37.9 | 21.0 |
| 2019 | 13362 | 2289 | 41.5 | 468 | 378 | 0.0 | 0.2 | 1.1 | 0.2 | 26.0 | 3.7 | 4.4 | 39.4 | 19.8 |

## Step 4b - no_price decomposition by cause (gate_panel filer-months 2013-01..2019-12, F = with_imputed_zero/raw)

- i: CIK not present in raw/sec/2026-11-30/company_tickers.json
- ii: CIK in file; at least one of its file tickers was sent to Yahoo (univ_ticker_list) and none has rows in px_univ_meta
- iii: CIK in file and a file ticker has Yahoo rows, but (a) a file ticker with data, or the gate_panel ticker, is listed for another CIK in the current file, or (b) the earliest Yahoo first_bar among its tickers is after the 10-K filing_date
- iv: everything else (file ticker with Yahoo data from before the filing date and no CIK conflict; split by gate_panel status), plus 'never queried' shown separately
- F: with_imputed_zero / raw arm, F of the 10-K used at that formation (gate_panel accn)
- population: gate_panel filer-months, formations 2013-01..2019-12 (gate_panel already excludes current-SIC 6000-6999/4900-4999 and foreign-form filers)

| F bucket | eligible filer-months | no_price %% | no_price n | i_not_in_company_tickers | ii_in_file_yahoo_empty | iii_mapping_risk_ticker_other_cik | iii_mapping_risk_yahoo_starts_after_filing | iv_in_file_but_ticker_never_queried | iv_other | iv_other by gate status |
|---|---|---|---|---|---|---|---|---|---|---|
| F0-1 | 2507 | 66.1 | 1656 | 1587 (95.8%) | 0 | 0 | 34 (2.1%) | 35 (2.1%) | 0 | {} |
| F2-7 | 86576 | 49.5 | 42873 | 40508 (94.5%) | 0 | 0 | 1120 (2.6%) | 757 (1.8%) | 488 (1.1%) | {'unmapped': 457, 'no_price_delisted': 26, 'rejected_identity_only': 5} |
| F8-9 | 6792 | 39.3 | 2669 | 2446 (91.6%) | 0 | 0 | 98 (3.7%) | 81 (3.0%) | 44 (1.6%) | {'unmapped': 44} |
| F_missing | 335349 | 65.9 | 220886 | 207158 (93.8%) | 121 (0.1%) | 0 | 7824 (3.5%) | 4017 (1.8%) | 1766 (0.8%) | {'unmapped': 1442, 'no_price_delisted': 189, 'rejected_identity_only': 122, 'no_price_at_t': 13} |

## Step 5 - the 3690 'no comparative Assets instant (350-380 d)' filings (t106u non-financial population), causes from companyfacts

| cause | count |
|---|---|
| assets_tag_not_in_this_accession | 3028 |
| only_current_instant_no_comparative_tagged | 323 |
| comparative_outside_350_380d | 161 |
| assets_tag_not_in_this_accession_but_non_USD_unit | 94 |
| ambiguous_more_than_one_instant_in_350_380d | 75 |
| only_later_dates_tagged | 9 |

comparative_outside_350_380d offsets (days before current end, first comparative): 0-29: 1, 30-59: 35, 60-89: 44, 90-119: 19, 120-149: 5, 150-179: 1, 180-209: 11, 210-239: 2, 240-269: 4, 270-299: 16, 300-329: 6, 330-359: 10, 390-419: 2, 450-479: 1, 480-509: 1, 720-749: 3

- assets_tag_not_in_this_accession e.g. CIK 1961 0001264931-12-000233 end 2011-12-31; CIK 1961 0001264931-15-000165 end 2014-12-31; CIK 1961 0001264931-16-000339 end 2015-12-31
- only_current_instant_no_comparative_tagged e.g. CIK 5656 0001052918-13-000250 end 2012-05-31; CIK 18172 0000018172-18-000007 end 2017-12-31; CIK 23194 0001564590-19-005805 end 2018-12-31
- ambiguous_more_than_one_instant_in_350_380d e.g. CIK 7084 0000007084-19-000012 end 2018-12-31; CIK 19411 0001558370-19-001288 end 2018-12-31; CIK 26076 0001558370-19-011159 end 2019-09-30
- comparative_outside_350_380d e.g. CIK 7332 0000007332-12-000003 end 2012-02-27; CIK 7332 0000007332-18-000016 end 2018-03-01; CIK 8411 0000008411-15-000112 end 2015-06-30
- assets_tag_not_in_this_accession_but_non_USD_unit e.g. CIK 16875 0000016875-17-000015 end 2016-12-31; CIK 16875 0000016875-18-000029 end 2017-12-31; CIK 16875 0000016875-19-000017 end 2018-12-31
- only_later_dates_tagged e.g. CIK 88941 0001193125-12-140125 end 2011-01-29; CIK 820771 0001524829-13-000061 end 2012-04-30; CIK 885639 0001193125-12-119732 end 2011-01-28
