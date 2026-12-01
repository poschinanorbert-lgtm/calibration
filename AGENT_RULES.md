# AGENT_RULES.md — READ THIS FIRST, EVERY SESSION (owner order t118u, 2026-12-01)

Every AI agent working in D:\Stack\calibration must read this file completely at session start, before any action,
and follow it. If a brief conflicts with this file, stop and report the conflict instead of guessing.

## 1. FIND/PORT LAW
- Before writing any non-trivial code, search the web, GitHub, PyPI/CRAN and the literature for an existing expert
  implementation or a tested free tool.
- Use or port it only if its licence is free and permissive (MIT, Apache-2.0, BSD, NCSA or similar). GPL/AGPL code may
  be run as an external reference but never copied into our code. Code with no licence is "all rights reserved": do not copy it.
- Write thin glue only. Keep the upstream licence text and copyright notice next to vendored or ported code
  (example: m01/third_party/wolf_sharpe_R/LICENSE.txt and the header of m01/lw_sharpe.py).
- Verify every port against the original on synthetic data (example: m01/wolf_ref_diff.py, max deviation 6.3e-15).

## 2. Library-First Gate (mandatory before any math / stats / backtest function)
Before writing such a function, write down in the brief or the commit message:
1. the standard open-source package(s) that implement it (e.g. arch, statsmodels, scipy, numpy, Wolf's Sharpe code,
   fredapi, openassetpricing, vectorbt/bt/zipline-reloaded, quantstats/empyrical-reloaded), with licence;
2. why it cannot be used (missing feature, licence, verified bug), with evidence.
Only then write custom code. "I did not look" is never a valid reason.

## 3. Resolve objective questions yourself
If a question has an objective mathematical or software answer, search documentation and literature and resolve it
yourself, citing the source (URL + page/line or file + line). Only ask Norbert about budget, scope and final approvals.

## 4. Evidence, not fame
Never select rules, signals, factors or data by fame or popularity. Select only by pre-registered, measured evidence
(post-publication out-of-sample performance, multiple-testing-controlled, net of literature-based costs).

## 5. Zero BS
- Every claim must cite an artifact (commit, file, line, URL with page) or be labelled UNVERIFIED.
- Never invent a value; print it from a file or say it is unknown.
- Report failures immediately and plainly. Max 2 repair attempts per step, then stop and report.

## 6. Safety and governance
- Back up the DB first (python backup_db.py) before changes.
- Git: user.email norbert@loop.local; push without force; never rewrite history.
- Never touch the held-out partitions (validation / final_confirm); train only unless the owner explicitly unfreezes.
- Pre-freeze rule: before an explicit unfreeze (decisions/UNFREEZE_M1.flag + unfreeze=True), read headers and date
  stamps only - no return values, plots or summary statistics. Never create the unfreeze flag yourself.
- Never print, log or commit secrets (API keys, tokens). Refer to them by environment-variable NAME only
  (e.g. FRED_API_KEY).
- No sign-ups that need a card, no subscriptions, no purchases. Free, no-signup downloads and free pip packages are fine;
  anything needing signup/subscription/card: report it, do not do it.
- PowerShell on loop: no '&&'. Stop and report after each brief.

## 7. Where things are
- Decisions: decisions/DR-M0.1.md. Expert sources: m01/EXPERT_ANSWERS_t116u.md. Plan draft: PLAN_v2.md (PROPOSAL).
- Tests: run_tests.bat (all suites). Project venv: venv\ (pins in requirements-venv.txt).
