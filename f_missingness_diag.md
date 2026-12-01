# F-score missingness diagnostic (t106u) - measured, no rules changed, no returns

Population: fs_inputs 10-Ks filed 2012-01-01..2019-11-30 (n=39736). fs_inputs was already restricted to filers whose CURRENT sec_filer.sic (SEC submissions) is NULL or outside 6000-6999/4900-4999. SIC per accession: SEC FSN notes sub.tsv 'sic' (2012q1_notes.zip..2019q4_notes.zip, 32 quarters). F arm: with_imputed_zero/raw unless stated.

## 1 SIC

| measure | count |
|---|---|
| n | 39736 |
| fsn_sic_missing | 2314 |
| fsn_6000_6999 | 626 |
| fsn_4900_4999 | 40 |
| filer_sic_null | 439 |
| fsn_missing_and_filer_sic_null | 432 |
| fsn_missing_but_filer_sic_fin | 0 |
| fsn_fin_but_filer_sic_null | 0 |
| all_sec10k_10K_n | 61257 |
| all_sec10k_fsn_6000_6999 | 13103 |
| all_sec10k_fsn_4900_4999 | 2276 |
| all_sec10k_fsn_missing | 8288 |
| all_sec10k_filer_sic_6000_6999 | 18497 |
| all_sec10k_filer_sic_4900_4999 | 2390 |

## 2 Non-financials (FSN sic not 6000-6999; FSN-missing kept)

| measure | count |
|---|---|
| n_nonfin | 39110 |
| n_nonfin_fsn_sic_missing | 2314 |
| no_prior_year_10K | 6242 |
| F_computable_with_imputed_raw | 8374 |
| F_computable_without_imputed_raw | 5932 |
| F_computable_nonfin_and_FSN_sic_known | 8373 |
| no_prior: no_comparative_assets_instant_350_380d | 3690 |
| no_prior: no_earlier_10K_with_that_period_end | 2552 |

| signal | missing (with_imputed) | missing (without_imputed) |
|---|---|---|
| roa | 492 | 492 |
| cfo | 375 | 375 |
| droa | 5159 | 5159 |
| accrual | 513 | 513 |
| dlev | 15828 | 21500 |
| dcr | 6394 | 6394 |
| eq_offer | 6223 | 6223 |
| dgm | 18400 | 18400 |
| dturn | 12405 | 12405 |

Leverage-missing breakdown (rows with a prior 10-K):

| arm | cause | count |
|---|---|---|
| both_arms | no_debt_basis(t-1 or t): no_debt_tag_and_imputed_test_failed_or_no_inputs | 13521 |
| without_arm_only | imputed_zero_pair_imputed_zero->imputed_zero | 4923 |
| both_arms | basis_mismatch_total_from_parts->total | 594 |
| both_arms | basis_mismatch_noncurrent_only->total | 380 |
| without_arm_only | imputed_zero_pair_imputed_zero->total | 312 |
| both_arms | basis_mismatch_total->total_from_parts | 252 |
| both_arms | basis_mismatch_noncurrent_incl_capital_lease->total | 218 |
| both_arms | basis_mismatch_total->noncurrent_incl_capital_lease | 189 |
| both_arms | basis_mismatch_total->noncurrent_only | 188 |
| without_arm_only | imputed_zero_pair_total->imputed_zero | 168 |
| both_arms | basis_mismatch_total_from_parts->noncurrent_only | 105 |
| both_arms | basis_mismatch_noncurrent_only->total_from_parts | 100 |
| both_arms | imputed_zero_pair_imputed_zero->imputed_zero | 74 |
| without_arm_only | imputed_zero_pair_imputed_zero->noncurrent_only | 70 |
| without_arm_only | imputed_zero_pair_imputed_zero->total_from_parts | 65 |
| both_arms | same_basis_but_assets_missing | 59 |
| both_arms | no_debt_basis(t-1 or t): negative_ltd | 51 |
| without_arm_only | imputed_zero_pair_total_from_parts->imputed_zero | 46 |
| without_arm_only | imputed_zero_pair_noncurrent_only->imputed_zero | 40 |
| both_arms | basis_mismatch_total_from_parts->noncurrent_incl_capital_lease | 29 |
| without_arm_only | imputed_zero_pair_imputed_zero->noncurrent_incl_capital_lease | 25 |
| without_arm_only | imputed_zero_pair_noncurrent_incl_capital_lease->imputed_zero | 23 |
| both_arms | basis_mismatch_noncurrent_only->noncurrent_incl_capital_lease | 22 |
| both_arms | basis_mismatch_noncurrent_incl_capital_lease->total_from_parts | 20 |
| both_arms | basis_mismatch_noncurrent_incl_capital_lease->noncurrent_only | 12 |
| both_arms | imputed_zero_pair_imputed_zero->total | 9 |
| both_arms | imputed_zero_pair_imputed_zero->noncurrent_only | 2 |
| both_arms | imputed_zero_pair_noncurrent_incl_capital_lease->imputed_zero | 1 |
| both_arms | other | 1 |
| both_arms | imputed_zero_pair_total->imputed_zero | 1 |

## 3 Gross-margin missing (non-fin, with prior 10-K): 18400

| category | count |
|---|---|
| revenue_missing_t_or_t-1 (REVENUE_TAGS rule) | 12221 |
| no_cogs_business_model_candidate (revenue t and t-1, no GrossProfit*/CostOf* tag in either accession) | 3391 |
| cogs_family_tag_present_but_rule_gave_no_gp | 2627 |
| gp_present_both_but_ratio_undefined | 161 |

Top 15 revenue/cost/expense tags in the 3391 no_cogs candidates (current accession):

| tag | filings |
|---|---|
| Revenues | 2612 |
| IncomeTaxExpenseBenefit | 2475 |
| GeneralAndAdministrativeExpense | 2264 |
| InterestExpense | 2213 |
| OperatingExpenses | 1805 |
| DeferredIncomeTaxExpenseBenefit | 1741 |
| DeferredFederalIncomeTaxExpenseBenefit | 1558 |
| CurrentFederalTaxExpenseBenefit | 1555 |
| CurrentStateAndLocalTaxExpenseBenefit | 1533 |
| CurrentIncomeTaxExpenseBenefit | 1525 |
| OtherNonoperatingIncomeExpense | 1478 |
| IncomeTaxReconciliationIncomeTaxExpenseBenefitAtFederalStatutoryIncomeTaxRate | 1459 |
| NonoperatingIncomeExpense | 1430 |
| DeferredStateAndLocalIncomeTaxExpenseBenefit | 1415 |
| PrepaidExpenseAndOtherAssetsCurrent | 1400 |

Top COGS-family tags present where the rule gave no gross profit:

| tag | filings |
|---|---|
| GrossProfit | 723 |
| CostOfServices | 340 |
| CostOfRevenue | 323 |
| CostOfGoodsSold | 311 |
| CostOfGoodsAndServicesSold | 249 |
| CostOfGoodsSoldExcludingDepreciationDepletionAndAmortization | 203 |
| CostOfPropertyRepairsAndMaintenance | 153 |
| CostOfReimbursableExpense | 124 |
| CostOfServicesExcludingDepreciationDepletionAndAmortization | 111 |
| CostOfServicesDepreciationAndAmortization | 74 |
| CostOfGoodsSoldDirectMaterials | 69 |
| CostOfServicesMaintenanceCosts | 62 |
| CostOfPurchasedOilAndGas | 52 |
| CostOfServicesDirectTaxesAndLicensesCosts | 52 |
| CostOfServicesOilAndGas | 49 |

xbrl_items gp_reason (current filing, gp null): no_direct 12019, gp_outside_plus_minus_revenue 426, negative_cogs 16, negative_revenue 7, negative_revenue,negative_cogs 1, ambiguous:GrossProfit 1
Tag scan: tags = us-gaap tags with any USD fact carrying the accession number (any period, any form row)

## 4 Median total assets ($M), non-fin

| filing year | F computable (n) | F incomplete (n) |
|---|---|---|
| all | 604 (8374) | 92 (30736; 3444 with assets null) |
| 2012 | 3565 (288) | 79 (5233) |
| 2013 | 565 (921) | 73 (4382) |
| 2014 | 439 (1208) | 66 (4046) |
| 2015 | 489 (1230) | 81 (3874) |
| 2016 | 511 (1230) | 110 (3540) |
| 2017 | 583 (1179) | 94 (3384) |
| 2018 | 640 (1199) | 119 (3217) |
| 2019 | 604 (1119) | 168 (3060) |

## 5a % no_price by formation year x F bucket (gate_panel filer-months, non-fin by FSN sic, F computable; 6601 FSN-financial gate_panel rows dropped)

| year | F0-1 | F2-7 | F8-9 |
|---|---|---|---|
| 2013 | 70.4% (n=230) | 54.0% (n=7487) | 34.3% (n=629) |
| 2014 | 73.7% (n=426) | 55.7% (n=12250) | 50.7% (n=1025) |
| 2015 | 72.8% (n=437) | 55.2% (n=13575) | 44.6% (n=1142) |
| 2016 | 62.9% (n=428) | 51.9% (n=13655) | 44.2% (n=872) |
| 2017 | 62.0% (n=303) | 47.7% (n=13302) | 40.3% (n=1029) |
| 2018 | 71.3% (n=307) | 43.4% (n=13335) | 32.2% (n=1030) |
| 2019 | 55.6% (n=320) | 40.4% (n=12754) | 28.1% (n=1039) |
| all | 67.2% (n=2451) | 49.5% (n=86358) | 39.4% (n=6766) |

## 5b Funnel by filing year (all sec_10k 10-K filings)

| year | 10-Ks | % SIC 6000-6999 | % SIC 4900-4999 | % missing XBRL inputs (of non-fin non-util) | F computable | in gate_panel | % no_price of those |
|---|---|---|---|---|---|---|---|
| 2012 | 8393 | 28.0 | 3.6 | 95.0 | 288 | 288 | 41.7 |
| 2013 | 8105 | 28.5 | 3.7 | 83.3 | 920 | 920 | 55.9 |
| 2014 | 8084 | 29.1 | 3.7 | 77.8 | 1206 | 1205 | 54.9 |
| 2015 | 7985 | 30.3 | 3.8 | 76.6 | 1229 | 1229 | 53.1 |
| 2016 | 7589 | 31.3 | 3.9 | 75.0 | 1230 | 1228 | 49.5 |
| 2017 | 7248 | 31.4 | 3.9 | 74.8 | 1179 | 1177 | 45.6 |
| 2018 | 7092 | 32.0 | 3.9 | 73.6 | 1199 | 1198 | 41.3 |
| 2019 | 6761 | 32.7 | 3.7 | 73.9 | 1119 | 1119 | 37.9 |

Notes: fin/util in 5b: FSN sic per accession, falling back to sec_filer sic when the accession is not in FSN; no_price statuses: unmapped, rejected_identity_only, no_price_delisted, no_price_at_t; gate_panel (formations) was built only from filers outside sec_filer SIC 6000-6999/4900-4999 and without foreign forms. 5b price status = gate_panel status at the first formation (2013-01..2019-12) in which the accession appears. 5b missing-XBRL denominator includes 10-Ks with no companyfacts file / not in fs_inputs.
