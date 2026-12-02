# TODO (NOT implemented in the first step). Owner: Norbert decides; nothing here is approved work.
Source of each item is marked: [t165u] = relayed in the owner's t165u/pt163u/pt164u messages (numbers copied from the relay,
not re-measured by me: UNVERIFIED by me); [mine] = found while building this step.

## Statistics (test machinery, m01 stays frozen until the owner says otherwise; any change to a frozen rule is one-way)
1. Make the bootstrap p-value the PRIMARY over the Newey-West normal p-value. [t165u] relayed example: EPq NW p 2.6e-11 vs
   bootstrap p 0.0038. UNVERIFIED by me.
2. Add a pure-random null set for the stock tests (fake rules judged at the SAME Holm threshold as the real family). [t165u]
3. Block-length sensitivity set {3, 6, 12} months next to the rule-of-thumb b = ceil(T^(1/3)). [t165u]
4. Document in the report: the pass rule uses a ONE-sided p-value but a TWO-sided 95% interval (stricter, not wrong). [t165u]
5. B = 10,000 gives a smallest bootstrap p of 1/10,001, which supports Holm families up to about m <= 500 (alpha/m must stay above 1e-4). [t165u]
6. Explain the earlier "2 of 114 fake rules passed" result: which threshold did the 2 crossing rules use; report the fakes' t-statistic distribution
   (about 5% should exceed 1.645, about 0.02% should exceed 3.5). Check the normal approximation 1 - Phi(t) with NW errors on short windows
   (use a t distribution or bootstrap and re-check). [t165u / pt165u]

## Claim handling
7. GEM (rule_03 is 12-month time-series momentum, long/flat, US only): mark GEM "not tested" - partial match, no inherited verdict. [t165u]
8. Donchian / Turtle (rule_08): the Tier-1 exclusion ("no peer-reviewed source") does not apply to a claim; the claim needs its OWN spec. [t165u]
9. Buffett claim comes after Faber. Not started.
10. Forward-only crypto confirmation (owner t161u): needs a defined forward start date, a minimum trade count per claim, and an
    "unconfirmable" class. [pt163u]

## Cost and scalping gates (from pt163u; proposals, not decided)
11. Rule-level cost gate from the frozen rule's own trade list on open-window data: holding-time distribution and gross move per trade vs cost
    (replaces a bar-size gate). Add a 0.5x-fee case. [pt163u]
12. Two oracles (generous High/Low fills for impossibility proofs; strict Open[t+1] fills for comparison); use only one-sided. [pt163u]
13. Planted edges into bootstrapped REAL returns; report family-wise error and power per effect size. [pt163u]
14. Record the month-selection rule (volatility ranking) with its hash in diagnostics. [pt163u]

## Form and tooling
15. [mine] Faber text was extracted with pdfminer.six from another project's venv (D:\Stack\extensii_offline\08_markitdown\run\venv).
    If bsd/ becomes permanent, pin pdfminer.six in requirements-venv.txt (a tracked pin file) - owner's call.
16. [mine] bsd tests are NOT in run_tests.bat (that file is hashed in governance_hashes.txt). Run: python -m unittest -v bsd.test_bsd
17. [mine] FROZEN_SPEC.yaml:102 says BY-FDR across the entire trial_log; stats.py:158-162 applies it over the current run only. Open.