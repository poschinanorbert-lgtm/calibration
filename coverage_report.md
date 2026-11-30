# Slice 1 step 0: universe + XBRL coverage report

Generated 2026-11-30T18:44:53Z UTC by sec_coverage.py. Draft rules from FROZEN_SPEC_DRAFT_v1.5.yaml (NOT frozen). No returns, no F-scores, no market-cap gate.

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
