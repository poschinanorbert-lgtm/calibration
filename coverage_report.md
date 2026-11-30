# Slice 1 step 0: universe + XBRL coverage report

Generated 2026-11-30T19:59:37Z UTC by sec_coverage.py. Draft rules from FROZEN_SPEC_DRAFT_v1.5.yaml (NOT frozen). No returns, no F-scores, no market-cap gate.

## Inputs (SEC bulk, User-Agent 'Norbert Stahl norbert@loop.local', fetched 2026-11-30)
- submissions.zip sha256 3a7a9116cfe0aa3141989f7bc849f2bdabb24c06255c80e44a9e92a34ff0c300
- companyfacts.zip sha256 4ff6e8eea3d1bca3999dd860a603caad5b090b3e614fa5c03cf48cd23a516b02
- company_tickers.json sha256 e7c4b10f0d1e52e297fa568f45895ae795136bc5424d109a7bd2a5ac775dae9b

## Universe per year (formation date = June 30; 10-K filed in prior 15 months; latest 10-K per CIK)

Eligible = 10-K filers minus CIKs that filed a 20-F/40-F in the same window, minus SIC 6000-6999 and 4900-4999 (current SIC). One-ticker = exactly one ticker for the CIK in today's company_tickers.json; multi-ticker CIKs (multi-class etc.) are excluded by the draft rule. Yahoo = share of the sampled CIKs eligible that year whose Yahoo history starts on/before the formation date.

| year | 10-K filers | excl 20-F/40-F | excl SIC 6xxx | excl SIC 49xx | SIC missing | eligible | one ticker | % | multi-ticker | no ticker | Yahoo sampled | with data | % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2013 | 8291 | 5 | 2283 | 312 | 67 | 5691 | 1657 | 29.12 | 104 | 3930 | 160 | 151 | 94.4 |
| 2014 | 8226 | 3 | 2316 | 317 | 70 | 5590 | 1727 | 30.89 | 106 | 3757 | 171 | 161 | 94.2 |
| 2015 | 8197 | 5 | 2348 | 309 | 73 | 5535 | 1829 | 33.04 | 116 | 3590 | 178 | 171 | 96.1 |
| 2016 | 7874 | 4 | 2336 | 307 | 85 | 5227 | 1911 | 36.56 | 126 | 3190 | 184 | 177 | 96.2 |
| 2017 | 7413 | 6 | 2255 | 299 | 91 | 4853 | 1997 | 41.15 | 132 | 2724 | 192 | 187 | 97.4 |
| 2018 | 7231 | 5 | 2254 | 288 | 90 | 4684 | 2099 | 44.81 | 132 | 2453 | 202 | 197 | 97.5 |
| 2019 | 7045 | 5 | 2213 | 272 | 95 | 4555 | 2213 | 48.58 | 136 | 2206 | 209 | 201 | 96.2 |
| 2020 | 6879 | 10 | 2187 | 265 | 92 | 4417 | 2334 | 52.84 | 142 | 1941 | 222 | 217 | 97.7 |
| 2021 | 7072 | 9 | 2335 | 250 | 99 | 4478 | 2546 | 56.86 | 172 | 1760 | 237 | 233 | 98.3 |
| 2022 | 7801 | 6 | 2699 | 248 | 115 | 4848 | 2818 | 58.13 | 239 | 1791 | 272 | 267 | 98.2 |
| 2023 | 7608 | 11 | 2589 | 244 | 131 | 4764 | 2907 | 61.02 | 259 | 1598 | 277 | 273 | 98.6 |
| 2024 | 7155 | 11 | 2394 | 242 | 154 | 4508 | 2996 | 66.46 | 264 | 1248 | 283 | 280 | 98.9 |
| 2025 | 6827 | 9 | 2327 | 243 | 168 | 4248 | 3104 | 73.07 | 286 | 858 | 294 | 292 | 99.3 |

## Yahoo sample

300 tickers sampled (seed 20261130) from 3186 single-ticker CIKs eligible in any year 2013-2025; 299 returned data, 1 empty/error. Raw CSVs cached in raw\yf_sample\2026-11-30 with SHA-256 in source_doc.

## XBRL line-item hit rate (% of eligible filers whose latest 10-K has a fact for the item via the ordered fallback list)

Match: same accession number, form 10-K, period end = 10-K reportDate; duration items 350-380 days; dei shares by accession only.

| year | NetIncome | Assets | CFO | LongTermDebt | CurrentAssets | CurrentLiabilities | Shares | Revenue | GrossProfit | COGS | StockholdersEquity |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2013 | 87.6 | 87.3 | 86.8 | 42.3 | 83.8 | 82.9 | 88.2 | 63.5 | 43.6 | 49.8 | 86.1 |
| 2014 | 89.4 | 89.1 | 88.8 | 45.0 | 85.3 | 85.0 | 89.9 | 65.6 | 44.2 | 50.8 | 87.5 |
| 2015 | 90.6 | 90.6 | 90.0 | 46.3 | 86.6 | 86.4 | 90.8 | 66.7 | 45.6 | 52.3 | 88.7 |
| 2016 | 91.7 | 91.1 | 91.0 | 48.0 | 87.3 | 87.1 | 91.5 | 67.8 | 45.3 | 53.0 | 89.6 |
| 2017 | 92.5 | 91.9 | 91.7 | 48.5 | 88.5 | 88.2 | 91.8 | 68.3 | 46.4 | 53.7 | 90.2 |
| 2018 | 92.3 | 92.1 | 91.7 | 50.1 | 88.8 | 88.5 | 91.5 | 68.2 | 46.3 | 54.4 | 90.6 |
| 2019 | 93.2 | 93.1 | 92.7 | 51.1 | 90.3 | 89.9 | 91.7 | 80.4 | 46.5 | 57.1 | 92.0 |
| 2020 | 93.6 | 93.4 | 92.9 | 50.4 | 90.8 | 90.7 | 91.7 | 81.7 | 46.5 | 57.4 | 92.8 |
| 2021 | 91.2 | 93.0 | 90.6 | 52.6 | 90.5 | 90.0 | 89.3 | 80.3 | 45.3 | 55.2 | 92.2 |
| 2022 | 93.2 | 94.0 | 92.6 | 51.0 | 91.4 | 91.8 | 90.7 | 79.1 | 45.4 | 55.1 | 93.6 |
| 2023 | 96.0 | 95.6 | 95.7 | 50.9 | 92.3 | 92.3 | 94.1 | 80.4 | 46.2 | 55.9 | 95.0 |
| 2024 | 97.6 | 97.7 | 97.5 | 52.4 | 92.3 | 92.2 | 95.6 | 81.9 | 47.7 | 57.4 | 96.7 |
| 2025 | 97.5 | 97.9 | 97.5 | 52.3 | 91.9 | 91.7 | 96.0 | 82.3 | 47.9 | 58.1 | 96.8 |

### Which fallback tag won (all years pooled)

- NetIncome: NetIncomeLoss 55128 (87.9%), _none 4033 (6.4%), ProfitLoss 2561 (4.1%), NetIncomeLossAvailableToCommonStockholdersBasic 1013 (1.6%)
- Assets: Assets 58704 (93.6%), _none 4031 (6.4%)
- CFO: NetCashProvidedByUsedInOperatingActivities 49413 (78.8%), NetCashProvidedByUsedInOperatingActivitiesContinuingOperations 8945 (14.3%), _none 4377 (7.0%)
- LongTermDebt: _none 31659 (50.5%), LongTermDebtNoncurrent 19702 (31.4%), LongTermDebt 6234 (9.9%), LongTermDebtAndCapitalLeaseObligations 3161 (5.0%), LongTermNotesPayable 1979 (3.2%)
- CurrentAssets: AssetsCurrent 56429 (89.9%), _none 6306 (10.1%)
- CurrentLiabilities: LiabilitiesCurrent 56262 (89.7%), _none 6473 (10.3%)
- Shares: EntityCommonStockSharesOutstanding 54738 (87.3%), _none 4654 (7.4%), WeightedAverageNumberOfSharesOutstandingBasic 2667 (4.3%), CommonStockSharesOutstanding 676 (1.1%)
- Revenue: Revenues 23635 (37.7%), _none 15988 (25.5%), RevenueFromContractWithCustomerExcludingAssessedTax 12404 (19.8%), SalesRevenueNet 8628 (13.8%), RevenueFromContractWithCustomerIncludingAssessedTax 2080 (3.3%)
- GrossProfit: _none 33680 (53.7%), GrossProfit 29055 (46.3%)
- COGS: _none 28246 (45.0%), CostOfGoodsAndServicesSold 14858 (23.7%), CostOfRevenue 13028 (20.8%), CostOfGoodsSold 6603 (10.5%)
- StockholdersEquity: StockholdersEquity 55582 (88.6%), _none 4768 (7.6%), StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest 2385 (3.8%)

GrossProfit/COGS: the table shows each separately; a filer can be covered by either (GrossProfit, or Revenue and COGS) - combined rate not computed here.

### Sign check (10-K facts expected >= 0)

| tag | values | negative |
|---|---|---|
| Assets | 144193 | 2 |
| AssetsCurrent | 131172 | 6 |
| CommonStockSharesOutstanding | 111547 | 14 |
| CostOfGoodsAndServicesSold | 57348 | 83 |
| CostOfGoodsSold | 33355 | 114 |
| CostOfRevenue | 46104 | 98 |
| EntityCommonStockSharesOutstanding | 63199 | 0 |
| LiabilitiesCurrent | 131027 | 7 |
| LongTermDebt | 37326 | 30 |
| LongTermDebtAndCapitalLeaseObligations | 15302 | 0 |
| LongTermDebtNoncurrent | 45966 | 18 |
| LongTermNotesPayable | 8023 | 0 |
| RevenueFromContractWithCustomerExcludingAssessedTax | 72110 | 6 |
| RevenueFromContractWithCustomerIncludingAssessedTax | 15616 | 0 |
| Revenues | 130034 | 121 |
| SalesRevenueNet | 86782 | 17 |
| WeightedAverageNumberOfSharesOutstandingBasic | 150746 | 17 |

## Limitations (read before using any number)

- company_tickers.json is CURRENT-ONLY: CIKs that were delisted, acquired or renamed have no ticker there. The one-ticker % for early years is therefore biased low and survivor-biased; it is not a point-in-time mapping.
- SIC is the CURRENT SIC in submissions, not point-in-time.
- 'Domestic' is approximated as: filed a 10-K and no 20-F/40-F in the same window. State of incorporation/headquarters is not used.
- Yahoo coverage is a 300-ticker sample of currently listed single-ticker CIKs, so it measures Yahoo history depth for survivors only, not coverage of the full historical universe.
- Market-cap / dollar-volume gates NOT computed: price coverage is a sample and incomplete.
- XBRL: a missing tag is reported as a miss; e.g. a company with zero long-term debt may simply not report a LongTermDebt tag. Not yet distinguished.
- Fallback lists are a draft; the known-answer test vs 3 hand-read 10-Ks is TODO.
- Only form '10-K' counted (10-K/A, 10-KT excluded).

## Slice 1A coverage patch (DRAFT v1.5 slice1a_additions; generated 2026-11-30T19:59:37Z UTC)

Same universe definition as above (eligible filers at June 30). 'before' = step-0 numbers; 'after' = Slice 1A rules.

### Ticker mapping and Yahoo identity

dei:TradingSymbol in companyfacts: 0 of 20629 files contain it, so no point-in-time ticker source was available; 'after' uses submissions + company_tickers.json (current only) with the cross-CIK overlap rule.
ticker_history_rec rows by status: ok 10493

| year | eligible | one ticker before % | one verified ticker after | % | CIKs with unverified ticker | Yahoo sampled | Yahoo data at formation (before) % | identity tested | identity pass | % |
|---|---|---|---|---|---|---|---|---|---|---|
| 2013 | 5691 | 29.12 | 1674 | 29.4 | 0 | 160 | 94.4 | 160 | 150 | 93.8 |
| 2014 | 5590 | 30.89 | 1743 | 31.2 | 0 | 171 | 94.2 | 171 | 159 | 93.0 |
| 2015 | 5535 | 33.04 | 1845 | 33.3 | 0 | 178 | 96.1 | 178 | 165 | 92.7 |
| 2016 | 5227 | 36.56 | 1931 | 36.9 | 0 | 184 | 96.2 | 184 | 171 | 92.9 |
| 2017 | 4853 | 41.15 | 2017 | 41.6 | 0 | 192 | 97.4 | 192 | 178 | 92.7 |
| 2018 | 4684 | 44.81 | 2123 | 45.3 | 0 | 202 | 97.5 | 202 | 188 | 93.1 |
| 2019 | 4555 | 48.58 | 2240 | 49.2 | 0 | 209 | 96.2 | 209 | 191 | 91.4 |
| 2020 | 4417 | 52.84 | 2357 | 53.4 | 0 | 222 | 97.7 | 222 | 203 | 91.4 |
| 2021 | 4478 | 56.86 | 2568 | 57.3 | 0 | 237 | 98.3 | 237 | 217 | 91.6 |
| 2022 | 4848 | 58.13 | 2849 | 58.8 | 0 | 272 | 98.2 | 272 | 249 | 91.5 |
| 2023 | 4764 | 61.02 | 2941 | 61.7 | 0 | 277 | 98.6 | 277 | 254 | 91.7 |
| 2024 | 4508 | 66.46 | 3033 | 67.3 | 0 | 283 | 98.9 | 283 | 259 | 91.5 |
| 2025 | 4248 | 73.07 | 3139 | 73.9 | 0 | 294 | 99.3 | 293 | 269 | 91.8 |

Identity sample overall: 300 tickers, 299 tested, 275 pass, 24 fail (dropped as recycled under the rule), 1 errors/empty.
Public-float flag (flag only): 2492 10-K checks with a ratio, 229 flagged outside 0.25x-4x (9.2%); 338 checks without a ratio (no_dei_shares 158, public_float_nonpositive 113, no_yahoo_bar_before_float_date 65, multiple_share_values(2) 2).

### Gross profit and long-term debt (% of eligible filers)

| year | GP before % (GrossProfit tag) | GP direct % | GP computed % | GP null % | LTD before % (old 4-tag list) | LTD real % | LTD imputed_zero % | LTD null % | no xbrl_items row |
|---|---|---|---|---|---|---|---|---|---|
| 2013 | 43.6 | 42.8 | 9.3 | 47.9 | 42.29 | 38.3 | 23.3 | 38.4 | 102 |
| 2014 | 44.24 | 42.9 | 9.7 | 47.4 | 45.03 | 41.2 | 23.4 | 35.5 | 88 |
| 2015 | 45.56 | 44.3 | 10.1 | 45.6 | 46.27 | 42.6 | 23.6 | 33.8 | 80 |
| 2016 | 45.28 | 44.0 | 10.8 | 45.3 | 47.96 | 44.4 | 22.1 | 33.5 | 78 |
| 2017 | 46.4 | 45.5 | 10.7 | 43.8 | 48.49 | 45.5 | 22.3 | 32.2 | 66 |
| 2018 | 46.31 | 45.7 | 11.1 | 43.2 | 50.09 | 47.4 | 22.0 | 30.6 | 54 |
| 2019 | 46.52 | 45.6 | 13.2 | 41.2 | 51.11 | 48.4 | 22.5 | 29.0 | 53 |
| 2020 | 46.48 | 45.7 | 13.2 | 41.1 | 50.37 | 43.8 | 19.1 | 37.1 | 41 |
| 2021 | 45.33 | 44.4 | 12.0 | 43.6 | 52.61 | 44.2 | 18.4 | 37.4 | 33 |
| 2022 | 45.44 | 44.6 | 11.6 | 43.8 | 50.95 | 43.4 | 20.4 | 36.3 | 24 |
| 2023 | 46.22 | 45.1 | 11.7 | 43.2 | 50.86 | 43.4 | 21.0 | 35.6 | 17 |
| 2024 | 47.69 | 46.1 | 12.0 | 41.9 | 52.42 | 45.1 | 18.8 | 36.0 | 15 |
| 2025 | 47.88 | 46.7 | 12.6 | 40.8 | 52.26 | 45.2 | 19.7 | 35.2 | 15 |

Debt transitions (consecutive fiscal years, all non-financial 10-Ks filed 2012-01-01..2025-06-30): real_to_real 22855, any_null 22789, zero_to_zero 8284, zero_to_real 858, real_to_zero 486

Top GP null reasons (all xbrl_items rows): no_direct; revenue:missing cogs:missing 14189; no_direct; revenue:ok cogs:missing 13313; gp_outside_plus_minus_revenue 771; no_direct; revenue:missing cogs:ok 449; negative_cogs 20; negative_revenue 11; no_direct; revenue:ambiguous:Revenues cogs:missing 3; ambiguous:GrossProfit 3

Top LTD null reasons (all xbrl_items rows): no LTD tag; imputation test failed 13688; no LTD tag; imputation inputs missing 7828; dcl_skipped_operating_lease_present; no_ltd_tag; impute inputs missing (total_liab/liab_current/assets) 48; negative_ltd:parts 22; negative_ltd:LongTermDebt 12; negative_ltd:LongTermDebtNoncurrent 3

### Slice 1A limitations

- No point-in-time ticker source: companyfacts has no dei:TradingSymbol. Ticker ranges are unknown (open), so the overlap rule marks every ticker shared by two CIKs today as unverified, and historical tickers of delisted/renamed companies are still missing.
- Identity check uses the first 10-K filed on/after 2012-03-31 as a proxy for 'first 10-K under that ticker'. Companies that filed 10-Ks before listing fail it (dropped by the rule even if not recycled).
- Public-float ratio mixes the float date (Q2 end) with the cover-page share count date; public float excludes affiliates, so ratios > 1 are normal.
- LTD 'before' used a 4-tag list incl. LongTermNotesPayable; the Slice 1A list has 3 tags (rule), so 'real' can be below 'before'.
- FINDING (KAT, verified in ITW 10-K acc 0000049826-24-000008): us-gaap:LongTermDebt includes current maturities (7,700 = 6,339 LongTermDebtNoncurrent + 1,361 LongTermDebtCurrent, $M). The rule order takes Noncurrent when present but falls back to LongTermDebt (total incl. current) otherwise (e.g. Target, Adobe KATs), so 'real' LTD mixes noncurrent and total definitions across companies. Not changed (rule frozen as written); needs a decision before F-scores.
- Total_Liabilities via LiabilitiesAndStockholdersEquity - StockholdersEquity counts noncontrolling interest as a liability (conservative: makes imputed_zero less likely).

## Slice 1A-2 (DRAFT v1.5 slice1a2_additions; generated 2026-11-30T19:59:52Z UTC)

### Long-term debt basis (% of eligible filers; new rule order LongTermDebt > Noncurrent+Current > Noncurrent only > capital-lease tag (cutoff) > imputed_zero > NULL)

| year | eligible | total | total_from_parts | noncurrent_only | noncurrent_incl_capital_lease | imputed_zero | null | Slice 1A real / imputed / null |
|---|---|---|---|---|---|---|---|---|
| 2013 | 5691 | 25.4 | 4.3 | 4.3 | 4.2 | 23.3 | 38.4 | 38.5 / 23.3 / 38.3 |
| 2014 | 5590 | 27.8 | 4.0 | 4.5 | 4.9 | 23.4 | 35.5 | 41.3 / 23.4 / 35.4 |
| 2015 | 5535 | 28.5 | 4.2 | 4.8 | 5.1 | 23.6 | 33.8 | 42.7 / 23.6 / 33.7 |
| 2016 | 5227 | 29.4 | 4.9 | 4.7 | 5.5 | 22.1 | 33.5 | 44.5 / 22.1 / 33.4 |
| 2017 | 4853 | 29.9 | 5.2 | 4.6 | 5.8 | 22.3 | 32.2 | 45.4 / 22.3 / 32.2 |
| 2018 | 4684 | 30.4 | 6.0 | 5.1 | 5.8 | 22.0 | 30.6 | 47.4 / 22.0 / 30.6 |
| 2019 | 4555 | 31.3 | 6.2 | 5.4 | 5.6 | 22.5 | 29.0 | 48.5 / 22.5 / 29.0 |
| 2020 | 4417 | 31.5 | 5.7 | 5.4 | 1.2 | 19.1 | 37.1 | 48.0 / 19.0 / 33.0 |
| 2021 | 4478 | 32.4 | 6.0 | 5.4 | 0.4 | 18.4 | 37.4 | 48.7 / 18.3 / 33.0 |
| 2022 | 4848 | 32.1 | 5.8 | 5.3 | 0.2 | 20.4 | 36.3 | 47.4 / 20.3 / 32.3 |
| 2023 | 4764 | 32.8 | 5.2 | 5.2 | 0.1 | 21.0 | 35.6 | 47.7 / 20.8 / 31.5 |
| 2024 | 4508 | 35.0 | 4.8 | 5.3 | 0.1 | 18.8 | 36.0 | 49.3 / 18.7 / 32.0 |
| 2025 | 4248 | 35.0 | 4.8 | 5.3 | 0.1 | 19.7 | 35.2 | 49.5 / 19.5 / 31.0 |

Delta-leverage eligibility (consecutive fiscal-year pairs, all non-financial 10-Ks 2012-2025): any_null allowed=0: 22789, real_to_real allowed=0: 2733, real_to_real allowed=1: 20122, real_to_zero allowed=1: 486, zero_to_real allowed=0: 858, zero_to_zero allowed=1: 8284

### ASC 842 transitions (ROU asset or current operating-lease liability absent/0 in t-1, > 0 in t), by fiscal year of t

2017: 4, 2018: 69, 2019: 2176, 2020: 950, 2021: 395, 2022: 515, 2023: 208, 2024: 150, 2025: 3

### Book equity <= 0 (StockholdersEquity of the 10-K used at formation)

| year | eligible | equity <= 0 | equity missing |
|---|---|---|---|
| 2013 | 5691 | 1249 | 1018 |
| 2014 | 5590 | 1287 | 929 |
| 2015 | 5535 | 1270 | 841 |
| 2016 | 5227 | 1260 | 720 |
| 2017 | 4853 | 1138 | 661 |
| 2018 | 4684 | 1020 | 624 |
| 2019 | 4555 | 953 | 550 |
| 2020 | 4417 | 902 | 490 |
| 2021 | 4478 | 838 | 513 |
| 2022 | 4848 | 951 | 499 |
| 2023 | 4764 | 998 | 436 |
| 2024 | 4508 | 967 | 330 |
| 2025 | 4248 | 864 | 329 |

### Historical tickers

- FSN probe 2016q2: Financial Statement and NOTES data set txt.tsv has dei:TradingSymbol (3,553 of 7,523 submissions; 10-K 402/858, 10-Q 2,844/5,980); plain Financial Statement data set: 0 rows. Of 5,462 unmapped eligible CIKs, 2,673 filed in 2016q2 and 1,317 carried a TradingSymbol.
- Downloaded 32 quarterly notes zips (2012q1..2019q4), total 12.9 GB.
- fsn_trading_symbol: 108719 rows, 7625 CIKs; 7755 values not ticker-shaped (dropped); 24305 all-lowercase values (upper-cased; some may be XBRL prefixes, not tickers).
- fsn_ticker_range: 8578 (CIK, ticker) ranges; 164 ticker_unverified (same ticker on two CIKs with overlapping filed-date ranges).
- Cover-page 32 KB pilot: 200 filings, 6 tickers found (3.0%), Range honored on 21 -> below the 10% gate, rest NOT run.
- Cover parser known-answer (full documents, not 32 KB): RadioShack 0000096289-14-000005 'trades under the symbol "RSH."' (byte offset 369,099), LinkedIn 0001271024-16-000035 'under the symbol “LNKD”' (76,256), Whole Foods 0000865436-16-000366 'under the symbol “WFM.”' (55,996): parser returns RSH, LNKD, WFM on the full text; 0/3 inside the first 32 KB (only ~4k text chars there).
- Yahoo identity on recovered FSN tickers (sample 300): 51 pass, 20 fail, 229 no data/error. Public-float flag: 90 checks with a ratio, 24 flagged (26.7%); 79 without a ratio.

### Ticker mapping before/after (eligible filers at June 30; after = current verified single ticker OR FSN point-in-time ticker filed in the prior 15 months)

| year | eligible | before % (Slice 1A) | current | added by FSN | after % |
|---|---|---|---|---|---|
| 2013 | 5691 | 29.4 | 1674 | 1177 | 50.1 |
| 2014 | 5590 | 31.2 | 1743 | 1161 | 51.9 |
| 2015 | 5535 | 33.3 | 1845 | 1263 | 56.2 |
| 2016 | 5227 | 36.9 | 1931 | 1564 | 66.9 |
| 2017 | 4853 | 41.6 | 2017 | 1464 | 71.7 |
| 2018 | 4684 | 45.3 | 2123 | 1358 | 74.3 |
| 2019 | 4555 | 49.2 | 2240 | 1271 | 77.1 |
| 2020 | 4417 | 53.4 | 2357 | 1226 | 81.1 |
| 2021 | 4478 | 57.3 | 2568 | 0 | 57.3 |
| 2022 | 4848 | 58.8 | 2849 | 0 | 58.8 |
| 2023 | 4764 | 61.7 | 2941 | 0 | 61.7 |
| 2024 | 4508 | 67.3 | 3033 | 0 | 67.3 |
| 2025 | 4248 | 73.9 | 3139 | 0 | 73.9 |

FSN covers filings 2012q1-2019q4 only, so 'added by FSN' for 2021+ comes only from filings up to 2019; 2020+ quarters not downloaded (out of scope).
Added tickers are NOT yet identity-verified one by one (sample only); treat 'after %' as an upper bound.

## Slice 1B (2026-11-30, user GO t101u) - steps 1-5; no Piotroski / legend returns computed

### 1b Symbol rule (all FSN (CIK, ticker) ranges with status ok)

| status | n |
|---|---|
| accepted_company_tickers | 2571 |
| accepted_identity | 184 |
| accepted_identity_firstbar_only | 143 |
| no_price_delisted | 4978 |
| rejected_identity | 538 |

Originally-lowercase TradingSymbol values (upper-cased before matching):

| status | n_originally_lowercase |
|---|---|
| accepted_company_tickers | 607 |
| accepted_identity | 99 |
| accepted_identity_firstbar_only | 60 |
| no_price_delisted | 2028 |
| rejected_identity | 231 |

### 1a + 3 Gates at the July formation of each year (first NYSE session of July)
Status = first gate failed, in this order: mapping -> price at t -> dei shares -> market cap >= $300M -> median 21d dollar volume >= $1M. Every eligible CIK is counted in exactly one column; nothing is dropped silently. no_price_delisted = 1a attrition tag.

| form_date | eligible_universe | unmapped | rejected_identity_only | no_price_delisted | no_price_at_t | no_shares | multi_class | no_mcap | below_mcap | insufficient_bars | below_liq | pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2013-07-01 | 5691 | 2836 | 146 | 940 | 112 | 95 | 0 | 3 | 709 | 0 | 36 | 814 |
| 2014-07-01 | 5553 | 2605 | 147 | 965 | 106 | 97 | 0 | 6 | 683 | 0 | 47 | 897 |
| 2015-07-01 | 5471 | 2308 | 164 | 1041 | 101 | 102 | 1 | 11 | 752 | 1 | 41 | 949 |
| 2016-07-01 | 5142 | 1645 | 195 | 1252 | 79 | 118 | 1 | 4 | 869 | 1 | 33 | 945 |
| 2017-07-03 | 4843 | 1329 | 195 | 1165 | 87 | 125 | 0 | 6 | 866 | 0 | 47 | 1023 |
| 2018-07-02 | 4649 | 1155 | 178 | 1065 | 79 | 152 | 0 | 5 | 863 | 1 | 45 | 1106 |
| 2019-07-01 | 4555 | 1025 | 162 | 997 | 100 | 157 | 0 | 3 | 922 | 0 | 57 | 1132 |
| 2020-07-01 | 4382 | 829 | 143 | 923 | 104 | 178 | 0 | 2 | 972 | 1 | 37 | 1193 |
| 2021-07-01 | 4474 | 1906 | 0 | 0 | 96 | 214 | 0 | 1 | 804 | 1 | 49 | 1403 |
| 2022-07-01 | 4833 | 1986 | 0 | 0 | 95 | 245 | 2 | 1 | 1103 | 0 | 47 | 1354 |
| 2023-07-03 | 4725 | 1789 | 0 | 0 | 85 | 216 | 1 | 1 | 1191 | 0 | 47 | 1395 |
| 2024-07-01 | 4434 | 1413 | 0 | 0 | 69 | 210 | 2 | 1 | 1263 | 0 | 44 | 1432 |
| 2025-07-01 | 4218 | 1084 | 0 | 0 | 66 | 222 | 1 | 1 | 1313 | 2 | 39 | 1490 |

Monthly formations, per-year summary:

| year | months | mean_eligible | mean_pass | min_pass | max_pass | mean_no_price_delisted |
|---|---|---|---|---|---|---|
| 2013 | 12 | 5712 | 802.8 | 759 | 847 | 930.2 |
| 2014 | 12 | 5548 | 882.4 | 860 | 901 | 957.8 |
| 2015 | 12 | 5451 | 922.8 | 889 | 949 | 1082 |
| 2016 | 12 | 5180 | 940.2 | 903 | 977 | 1258 |
| 2017 | 12 | 4863 | 1010 | 970 | 1042 | 1167 |
| 2018 | 12 | 4654 | 1078 | 1052 | 1106 | 1070 |
| 2019 | 12 | 4528 | 1114 | 1071 | 1137 | 1023 |
| 2020 | 12 | 4395 | 1180 | 1110 | 1256 | 869.3 |
| 2021 | 12 | 4448 | 1364 | 1290 | 1403 | 106.6 |
| 2022 | 12 | 4757 | 1362 | 1333 | 1418 | 0 |
| 2023 | 12 | 4761 | 1366 | 1328 | 1395 | 0 |
| 2024 | 12 | 4516 | 1430 | 1380 | 1468 | 0 |
| 2025 | 11 | 4270 | 1480 | 1431 | 1545 | 0 |

### 1c Delta-leverage arms (debt_transition pairs)

pairs 55272; allowed with_imputed_zero 29750; allowed without_imputed_zero 20122; imputed_zero->real pairs 858 (allowed only in the with arm).

### 5 Placebo harness (train partition) - summary JSON

```
{
 "spec_sha256": "0ebc0b42dee48e785bee082dfb73369832a8ab01b1ff57454f7ca472f5636a52",
 "formations": 84,
 "first": "2013-01-02",
 "last": "2019-12-02",
 "last_cohort_end": "2020-11-30",
 "panel_rows": 80996,
 "no_entry_bar": 0,
 "mid_hold_exits": 0,
 "tr_crosschecks": 155,
 "missing_rf_sessions": 0,
 "date_leak_checks": {
  "filing_after_t": 0,
  "entry_ne_t": 0,
  "end_after_outcome": 0,
  "exit_after_end": 0,
  "shares_after_t": 0
 },
 "universe_long_only": {
  "mean_excess": -0.001586136841501276,
  "median_excess": -0.0020775245406682366,
  "sd_excess": 0.009024286275298325,
  "t_mean": -0.28077086569105036,
  "t_sd": 1.4718622997477737,
  "t_pct": [
   -3.6832104933276733,
   -2.8736287628808914,
   -1.0853780865175593,
   -0.31865708903837986,
   0.5272389488474545,
   2.475874283574331,
   3.7778364042528025
  ],
  "share_abs_t_gt_1_96": 0.17,
  "n_abs_t_gt_1_96": 34,
  "max_abs_t": 4.291301116390222,
  "by_fdr_rejections": 6,
  "min_p": 1.7762925155712957e-05
 },
 "universe_long_short": {
  "mean_excess": -0.008606151432928654,
  "median_excess": -0.008285705497254535,
  "sd_excess": 0.014567048210281049,
  "t_mean": -1.057745139318469,
  "t_sd": 1.639387542732145,
  "t_pct": [
   -6.658350178697779,
   -3.5174717211377233,
   -1.9580137233452573,
   -0.9583227880892841,
   0.0072585024776312766,
   1.1054267708550913,
   1.6120204913627083
  ],
  "share_abs_t_gt_1_96": 0.26,
  "n_abs_t_gt_1_96": 52,
  "max_abs_t": 7.314065551476647,
  "by_fdr_rejections": 17,
  "min_p": 2.591786063902555e-13
 },
 "inA_legs": {
  "median_n_long": 167.0,
  "thin_cohort_formations_total": 0,
  "median_leg_mcap": 3035987878.178664,
  "median_leg_dollar_vol": 23648611.97090149,
  "base_set_median_size": 944.5
 },
 "inA_halt": {
  "observed_max_abs_t": 4.291301116390222,
  "shuffled_max_abs_t_p50": 4.704576868923394,
  "shuffled_max_abs_t_p99": 7.354417003349965,
  "halt": false
 },
 "topBMq_long_only": {
  "mean_excess": -0.0038361565283700173,
  "median_excess": -0.003995202720954387,
  "sd_excess": 0.019382994589463288,
  "t_mean": -0.2974406621271761,
  "t_sd": 1.4514094218406042,
  "t_pct": [
   -3.8431650305915555,
   -2.5106826498896915,
   -1.186944509185031,
   -0.3349156730873146,
   0.5623148413507866,
   2.062149031544003,
   3.3518150941389013
  ],
  "share_abs_t_gt_1_96": 0.165,
  "n_abs_t_gt_1_96": 33,
  "max_abs_t": 4.7388175098994685,
  "by_fdr_rejections": 4,
  "min_p": 2.149689899067177e-06
 },
 "topBMq_long_short": {
  "mean_excess": -0.009829305413690205,
  "median_excess": -0.009151150004832291,
  "sd_excess": 0.03203960330295167,
  "t_mean": -0.585377489442438,
  "t_sd": 1.701329612926364,
  "t_pct": [
   -5.863431230440051,
   -3.7466121873803933,
   -1.4768928154018421,
   -0.43577751151833855,
   0.5466604633666925,
   2.063446208830479,
   2.9025360129369724
  ],
  "share_abs_t_gt_1_96": 0.26,
  "n_abs_t_gt_1_96": 52,
  "max_abs_t": 5.900927795237065,
  "by_fdr_rejections": 14,
  "min_p": 3.6146308273677977e-09
 },
 "inB_legs": {
  "median_n_long": 29.5,
  "thin_cohort_formations_total": 401,
  "median_leg_mcap": 1407299061.1330962,
  "median_leg_dollar_vol": 12146952.248935223,
  "base_set_median_size": 168.0
 },
 "inB_halt": {
  "observed_max_abs_t": 4.7388175098994685,
  "shuffled_max_abs_t_p50": 4.129214685329602,
  "shuffled_max_abs_t_p99": 5.290841945276791,
  "halt": false
 },
 "HALT": false
}
```


### 2 Stooq check (2026-11-30)
BLOCKED: https://stooq.com/q/d/l/?s=aapl.us&i=d and ?s=ko.us returned HTTP 200 with a 796-byte JavaScript bot-verification page ('This site requires JavaScript to verify your browser'), not CSV. Per brief: stopped, no workaround. AAPL/KO convention comparison and the 20 delisted tickers: NOT DONE.

### Slice 1B findings (measured)
- Yahoo universe download: 7454 candidate tickers, 4237 files with rows, 4007 with non-null Close (px_univ, 18,502,230 rows); 3217 empty (Yahoo 'possibly delisted; no timezone found'). 9 curl timeouts in pass 1 were retried (pass 2: 0 timeouts).
- Gate spot checks (July formations, as-of mcap): AAPL 2014-07-01 560.34B, 2020-07-01 1581.17B; KO 186.18B / 191.90B; NVDA 10.34B / 233.64B; TSLA 29.79B / 200.17B.
- FSN tickers exist only for 2012q1-2019q4, so no_price_delisted is 0 from 2022 and unmapped jumps in 2021.
- mid_hold_exits = 0 in the train placebo: Yahoo has no history for delisted symbols, so every held stock is a survivor; the delisting stress scenarios had nothing to apply to. The gated universe is survivor-biased (no_price_delisted names are tagged but cannot be priced).
- PLACEBO CALIBRATION FAILURE (not a leak): random rules give |NW t| > 1.96 in 17% (long_only) / 26% (long_short) of 200 rules vs 5% expected, and BY-FDR rejects 4-17 random rules. Label-shuffled replicates show the same inflation (median of max|t| 4.70 universe, 4.13 topBMq), so the halt rule (as operationalised) did not fire: HALT=false. Newey-West lag 12 on 84 overlapping 12m cohorts is oversized; a t-stat from this estimator cannot be read against 1.96 for step 6.
- Long_short mean excess about -0.86% to -0.98% matches the fixed costs (2 x 20 bps + 50 bps borrow = 0.90%); long_only about -0.16% / -0.38% vs 20 bps cost.

## Spec v1.7 calendar-time placebo (2026-11-30, user GO t103u)

Label: survivor-only price universe (~800-1,500 stocks/yr pass the gates; Yahoo has no prices for delisted symbols, so delisted names are absent; no_price attrition reported alongside)

### no_price attrition per year (all monthly formations pooled; EDGAR eligible filer-months)

| year | filer-months | no_price | rate | pass |
|---|---|---|---|---|
| 2013 | 68538 | 48825 | 71.2% | 9633 |
| 2014 | 66575 | 46012 | 69.1% | 10589 |
| 2015 | 65415 | 43330 | 66.2% | 11074 |
| 2016 | 62154 | 38632 | 62.2% | 11283 |
| 2017 | 58361 | 33878 | 58.0% | 12116 |
| 2018 | 55849 | 30122 | 53.9% | 12939 |
| 2019 | 54332 | 27285 | 50.2% | 13362 |
| 2020 | 52743 | 24579 | 46.6% | 14157 |
| 2021 | 53370 | 24064 | 45.1% | 16365 |
| 2022 | 57082 | 24775 | 43.4% | 16343 |
| 2023 | 57137 | 23094 | 40.4% | 16387 |
| 2024 | 54186 | 18868 | 34.8% | 17165 |
| 2025 | 46972 | 13463 | 28.7% | 16275 |

Per-F-bucket attrition: NOT computed (no F-scores built; step C not run).

### Placebo, 200 random rules, train, calendar-time monthly returns (95 months 2013-01..2020-11; months with 12 active cohorts: 73)

| variant | mean excess/yr | share abs t>1.96 lag0 | lag3 | lag6 | alpha-t share | p95 abs t lag3 | p99 | max | alpha p95 | BY rejections | gate >10% |
|---|---|---|---|---|---|---|---|---|---|---|---|
| universe_long_only | -0.22% | 8.5% | 10.0% | 7.0% | 8.5% | 2.15 | 2.59 | 3.53 | 2.30 | 0 | no |
| universe_long_short | -1.02% | 14.0% | 17.0% | 17.0% | 20.0% | 2.67 | 3.15 | 3.78 | 2.73 | 0 | YES |
| topBMq_long_only | -0.43% | 6.0% | 5.0% | 5.5% | 7.5% | 1.96 | 2.68 | 2.82 | 2.19 | 0 | no |
| topBMq_long_short | -1.45% | 3.5% | 4.5% | 6.0% | 7.5% | 1.92 | 2.57 | 3.29 | 2.21 | 0 | no |

Direction of lag-3 exceedances (positive / negative t):

- topBMq_long_only: mean t -0.446, t>1.96: 0, t<-1.96: 10
- topBMq_long_short: mean t -0.337, t>1.96: 1, t<-1.96: 8
- universe_long_only: mean t -0.342, t>1.96: 4, t<-1.96: 16
- universe_long_short: mean t -0.860, t>1.96: 2, t<-1.96: 32

Halt (label-shuffled max abs t, 100 replicates): universe observed 3.53 vs p99 4.91; topBMq observed 2.82 vs p99 3.52; HALT=False.

GATE RESULT: STOP. universe_long_short lag-3 share = 17.0% > 10%. Step C (F-score inputs, Piotroski) NOT run.


## Spec v1.8 (t104u) - one-sided placebo gate, factor check, Piotroski on TRAIN (exploratory_only)

Factor sanity: corr(Mkt-RF, SPY monthly TR excess of RF), 2013-01..2020-11, n=95: **0.9955** (factor shifted -1 month: -0.1353); 1993-02..2026-09: 0.9874. SPY csv sha256 b64be623f66b94b1a9a7ed5e0d9bd1368fa338392b414d983b09ff8143c59894.
Alpha regression already used Mkt-RF, SMB, HML, RMW in v1.7 (not market-only); months now aligned by exact YYYY-MM key (ct_rules.align_factors).

| window | variant | right tail t>1.96 lag0 / lag3 / lag6 | alpha-t right tail | p95 signed t (lag3) | p95 signed alpha t | gate |
|---|---|---|---|---|---|---|
| train | universe_long_only | 1.5% / 2.0% / 1.5% | 1.0% | 1.33 | 1.49 | ok |
| train | universe_long_short | 1.0% / 1.0% / 1.0% | 1.0% | 0.88 | 0.90 | ok |
| train | topBMq_long_only | 0.0% / 0.0% / 0.0% | 0.5% | 1.14 | 1.20 | ok |
| train | topBMq_long_short | 0.0% / 0.5% / 1.0% | 2.0% | 1.31 | 1.30 | ok |
| sens 2017-19 | universe_long_only_sens1719 | 1.5% / 2.0% / 2.0% | 3.5% | 1.49 | 1.66 | ok |
| sens 2017-19 | universe_long_short_sens1719 | 1.0% / 1.0% / 1.0% | 0.5% | 1.10 | 1.41 | ok |
| sens 2017-19 | topBMq_long_only_sens1719 | 0.0% / 0.0% / 0.0% | 0.0% | 1.13 | 1.25 | ok |
| sens 2017-19 | topBMq_long_short_sens1719 | 0.5% / 0.5% / 1.0% | 0.5% | 1.13 | 1.33 | ok |

Piotroski (top B/M quintile, BE>0), labels: exploratory_only; survivor-only price universe (~800-1,500 stocks/yr pass the gates; Yahoo has no prices for delisted symbols, so delisted names are absent; no_price attrition reported alongside)

| window | variant | imputed | asc842 | n months | net excess %/yr | t lag3 | p_emp | alpha %/yr | alpha t | alpha p | med mcap long / short ($M) | thin long / short | verdict | fragile |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| train | long_only | with_imputed_zero | raw | 95 | -1.84 | -0.33 | 0.443 | -2.98 | -0.61 | 0.727 | 2123 / n/a | 98.8% / n/a | fail | robust |
| train | long_short | with_imputed_zero | raw | 29 | -24.03 | -0.90 | 0.667 | -17.61 | -0.65 | 0.742 | 2123 / 367 | 98.8% / 100.0% | fail | fragile |
| train | long_only | with_imputed_zero | asc842_adjusted | 95 | -1.84 | -0.33 | 0.443 | -2.98 | -0.61 | 0.727 | 2123 / n/a | 98.8% / n/a | fail | robust |
| train | long_short | with_imputed_zero | asc842_adjusted | 29 | -24.03 | -0.90 | 0.667 | -17.61 | -0.65 | 0.742 | 2123 / 367 | 98.8% / 100.0% | fail | fragile |
| train | long_only | without_imputed_zero | raw | 95 | -1.84 | -0.33 | 0.443 | -2.98 | -0.61 | 0.727 | 2123 / n/a | 98.8% / n/a | fail | robust |
| train | long_short | without_imputed_zero | raw | 22 | n/a | n/a | n/a | n/a | n/a | n/a | 2123 / 395 | 98.8% / 100.0% | underpowered | fragile |
| train | long_only | without_imputed_zero | asc842_adjusted | 95 | -1.84 | -0.33 | 0.443 | -2.98 | -0.61 | 0.727 | 2123 / n/a | 98.8% / n/a | fail | robust |
| train | long_short | without_imputed_zero | asc842_adjusted | 22 | n/a | n/a | n/a | n/a | n/a | n/a | 2123 / 395 | 98.8% / 100.0% | underpowered | fragile |
| sens1719 | long_only | with_imputed_zero | raw | 47 | -10.36 | -1.44 | 0.821 | -13.03 | -2.20 | 0.986 | 2406 / n/a | 97.2% / n/a | fail | robust |
| sens1719 | long_short | with_imputed_zero | raw | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 2406 / n/a | 97.2% / 100.0% | underpowered | robust |
| sens1719 | long_only | with_imputed_zero | asc842_adjusted | 47 | -10.36 | -1.44 | 0.821 | -13.03 | -2.20 | 0.986 | 2406 / n/a | 97.2% / n/a | fail | robust |
| sens1719 | long_short | with_imputed_zero | asc842_adjusted | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 2406 / n/a | 97.2% / 100.0% | underpowered | robust |
| sens1719 | long_only | without_imputed_zero | raw | 47 | -10.36 | -1.44 | 0.821 | -13.03 | -2.20 | 0.986 | 2406 / n/a | 97.2% / n/a | fail | robust |
| sens1719 | long_short | without_imputed_zero | raw | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 2406 / n/a | 97.2% / 100.0% | underpowered | robust |
| sens1719 | long_only | without_imputed_zero | asc842_adjusted | 47 | -10.36 | -1.44 | 0.821 | -13.03 | -2.20 | 0.986 | 2406 / n/a | 97.2% / n/a | fail | robust |
| sens1719 | long_short | without_imputed_zero | asc842_adjusted | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 2406 / n/a | 97.2% / 100.0% | underpowered | robust |

F-bucket no_price attrition (eligible filer-months, with_imputed_zero/raw arm):

- train F0-1: 1656 / 2507 = 66.1%
- train F2-7: 42873 / 86576 = 49.5%
- train F8-9: 2669 / 6792 = 39.3%
- train F_missing: 220886 / 335349 = 65.9%
- sens1719 F0-1: 593 / 986 = 60.1%
- sens1719 F2-7: 17362 / 39489 = 44.0%
- sens1719 F8-9: 1039 / 3122 = 33.3%
- sens1719 F_missing: 72291 / 124945 = 57.9%

