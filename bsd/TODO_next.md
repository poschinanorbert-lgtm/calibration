# TODO (NOT implemented). Nothing here is an owner decision and nothing here is one-way; the owner decides what happens to each item.
Source tags: [Claude] = a recommendation from Claude, relayed by the parent agent (t165u/t167u; some originally in pt163u-pt165u).
It is a recommendation, NOT a decision by Norbert. Numbers inside such items were copied from the relay, not re-measured by me:
UNVERIFIED by me. [mine] = found by Grok Bot while building this step.

## Statistics (test machinery, m01 stays frozen until the owner says otherwise; any change to a frozen rule is one-way)
1. Make the bootstrap p-value the PRIMARY over the Newey-West normal p-value. [Claude] relayed example: EPq NW p 2.6e-11 vs
   bootstrap p 0.0038. UNVERIFIED by me.
2. Add a pure-random null set for the stock tests (fake rules judged at the SAME Holm threshold as the real family). [Claude]
3. Block-length sensitivity set {3, 6, 12} months next to the rule-of-thumb b = ceil(T^(1/3)). [Claude]
4. Document in the report: the pass rule uses a ONE-sided p-value but a TWO-sided 95% interval (stricter, not wrong). [Claude]
5. B = 10,000 gives a smallest bootstrap p of 1/10,001, which supports Holm families up to about m <= 500 (alpha/m must stay above 1e-4). [Claude]
6. Explain the earlier "2 of 114 fake rules passed" result: which threshold did the 2 crossing rules use; report the fakes' t-statistic distribution
   (about 5% should exceed 1.645, about 0.02% should exceed 3.5). Check the normal approximation 1 - Phi(t) with NW errors on short windows
   (use a t distribution or bootstrap and re-check). [Claude]

## Claim handling
7. GEM (rule_03 is 12-month time-series momentum, long/flat, US only): mark GEM "not tested" - partial match, no inherited verdict. [Claude]
8. Donchian / Turtle (rule_08): the Tier-1 exclusion ("no peer-reviewed source") does not apply to a claim; the claim needs its OWN spec. [Claude]
9. Buffett claim: draft form + card written (bsd/claims/buffett_90_10.yaml), no data run, nothing frozen. [Claude] recommended splitting testable from untestable and fixing proxy, rebalancing, cost and window first. Open: the owner defines a benchmark for 'high-fee managers' (else P2 stays untestable); freeze and any data run need the owner's go.
10. Forward-only crypto confirmation (owner t161u): needs a defined forward start date, a minimum trade count per claim, and an
    "unconfirmable" class. [Claude]

## Cost and scalping gates ([Claude] proposals, not decided)
11. Rule-level cost gate from the frozen rule's own trade list on open-window data: holding-time distribution and gross move per trade vs cost
    (replaces a bar-size gate). Add a 0.5x-fee case. [Claude]
12. Two oracles (generous High/Low fills for impossibility proofs; strict Open[t+1] fills for comparison); use only one-sided. [Claude]
13. Planted edges into bootstrapped REAL returns; report family-wise error and power per effect size. [Claude]
14. Record the month-selection rule (volatility ranking) with its hash in diagnostics. [Claude]

## Form and tooling
15. [mine] Faber text was extracted with pdfminer.six from another project's venv (D:\Stack\extensii_offline\08_markitdown\run\venv).
    If bsd/ becomes permanent, pin pdfminer.six in requirements-venv.txt (a tracked pin file) - owner's call.
16. [mine] bsd tests are NOT in run_tests.bat (that file is hashed in governance_hashes.txt). Run: python -m unittest -v bsd.test_bsd
17. [mine] FROZEN_SPEC.yaml:102 says BY-FDR across the entire trial_log; stats.py:158-162 applies it over the current run only. Open.
18. [Claude] Test isolation: bsd/dbguard.py makes any non-read-only open of the repo's spine.db / calib.db / predictions.db raise DBWriteAttempt.
    bsd tests install it. 12 legacy tests fail loudly under it (they open spine.db through spine_db.connect with a plain connection:
    test_spine.py 10, test_draft_v15.py 2; the last two also write audit rows). Fix = give spine_db.connect a read-only option or point those
    tests at a temp copy; spine_db.py and the tests are hashed/governed, so I did not touch them. Run with the guard: python -m bsd.guarded_run <module|script.py>
19. [Claude] Faber link: A2/A3/A4/A6 checked against m01/tier1.py by executable tests (all SAME, so the link stays 'adapted'). If the rule or a test ever
    differs, the schema forces match_level mapping_not_equivalent, reuse false, card reads UNTESTED, and nothing is re-run.
20. [mine] Letter text for Buffett: pdfminer extraction as for Faber (same pin question as item 15).
21. [pt169u] Legacy suite on a temp COPY: python -m bsd.guarded_run --db-copy <targets> (done; 211/212, only test_repo_flag_absent fails).
    run_tests.bat itself still uses system python and the REAL spine.db. Owner decision: replace its body with the --db-copy call
    (hashed file: needs an owner-approved edit + governance_hashes update), or keep running the wrapper by hand.
22. [pt169u] Audit rows 24/23 kept and documented in bsd/AUDIT_ROWS_NOTE_20261202.md. Integrity check: python -m bsd.verify_db_integrity.
23. [pt169u] Buffett: owner to decide (a) whether the one descriptive run TR1 gets a trial_log row (657 -> 658, outside Holm/DSR),
    (b) the T9/T11/T12 thresholds (proposals in the YAML) before any freeze, (c) a P2 benchmark or leave P2 untestable.
24. [pt169u] Financial Wisdom 200-day: link to rule_02 failed the gate (F5 'previous 200 days', F6 S&P 500 price vs CRSP total return).
    Status draft, untested. Captions are auto-generated (ASR) only: owner to decide whether ASR text is acceptable as a source
    or whether a human check against the audio is required before any freeze.

25. [t172u] DONE: run_tests.bat now runs all suites through guarded_run --db-copy (owner-approved edit; old file run_tests.bat.bak_t172u; local governance_hashes.txt note, not a frozen-rule change). Still open: RFC3161 stamping of governance_hashes (external network action; owner decides).
26. [t172u] DONE in the DRAFT only: Buffett TR1 marked holm_family descriptive_only / exclude_from_holm; trial_log_write only_when_run (trial_log still 657). Draft thresholds T9/T11/T12 are in bsd/tricks.py + the YAML. Owner to decide: (a) freeze the numbers 0.98/0.05, 30 events/120 months, 60-month floor; (b) the T12 DESCRIPTIVE rule (sign flip of excess return vs T-bills, or max-drawdown ratio > 2x) is a [PROPOSAL]; (c) T11 clause redundancy (periodic < 120 months adds nothing beyond < 30 events); keep or drop.
27. [t172u] Financial Wisdom quotes f1-f9 checked against the audio with faster-whisper (medium.en and small.en): 9/9 match, only f7 'Faber' vs 'Farber' (name spelling). Source quality now asr_audio_checked. Ran on the agent box (yt-dlp on loop got HTTP 403 from YouTube for audio). Owner decides whether a human listen is still wanted (the F5 'previous 200 days' meaning stays ambiguous).
28. [t172u] P2 'better than high-fee managers' stays untestable (no benchmark, no fee-level data defined).

29. [t174u/t175u] Backlog: ingest S&P 500 total-return data (free source, license-checked) and measure tracking error of the Ken French all-US-stock series against it, so proxy_status: unverified_in_repo can be cleared (or replaced with the measured error) on every affected card (Buffett, Faber, Financial Wisdom). Do not invent a figure before the data is in the repo. No data run and no freeze is implied by this ticket.
30. [t174u/t175u] DONE in the draft only: T12 on Buffett is not_assessable (no benchmark); the descriptive T12 proposal was dropped. T9 reserved for structural mismatches; Ken French proxy is a data note, not a T9 trigger. Benchmark hierarchy (claimant_quote | tester_default_asset_bh | tester_default_rf | none) is in the schema; Buffett stays none. Every applicable trick prints as DETECTED / NOT DETECTED / NOT CHECKED: <reason>. FW quote timestamp ranges and Whisper model revisions are on the card.

31. [t177u] DONE: T11 threshold frozen (owner one-way, sha256 9005fb1daedd7fba91912fa849425ddb28d1f71bd8ecbec006d6e7017c0ef016). Buffett card/YAML frozen (t177u). T11 DETECTED from the calendar (6 traded rebalances, 82 months). No data run, no trial 658, no flag. T9 and T12 stay draft.
