# Note: test artifacts in spine.db audit tables (2026-12-02)

Written 2026-12-02 (Europe/Bucharest) by Grok Bot (executor), step 2 of the owner's GO (pt169u). **No row was deleted or changed.** This note is the only record; nothing was written to any database.

## The rows
| Table | rowid | Content | When (UTC in the row -> Europe/Bucharest) | Origin |
|---|---|---|---|---|
| `exclusion_applied` | 24 (row 24 of 24) | `('2026-12-02T09:44:05Z', 'KO', '2001-09-12', 0.18, spec_hash 28c72e21...0bee)` | 09:44:05 UTC = 11:44:05 | test artifact: `test_draft_v15.py` (`test_exclusion_applied_logged_with_spec_hash`, line 77) run unguarded against the real spine.db during the Faber step-1 test run |
| `revision_log_draft15` | 23 (row 23 of 23) | `(id None, 'KO', 'draft15:all', '2026-12-02T09:44:07Z', 'draft15_match', ..., rows_changed 0, max_abs_diff 0.0, '[]', 'raw\spine\2026-11-30\refetch_192203')` | 09:44:07 UTC = 11:44:07 | test artifact: `test_draft_v15.py` (`test_real_ko_refetch_under_draft_rule`) via `draft_v15.py:104-105` |

[VERIFIED SOURCE] Rows read read-only from spine.db on 2026-12-02; the 11:36 backup (`backups/spine.db.20261202_113602.zip`) has 23 / 22 rows, so these two rows were added after it.
Earlier rows of both tables (e.g. 2026-12-01 17:19 and 18:22 UTC) have the same KO pattern and look like earlier runs of the same test [UNVERIFIED: not traced].

## Who reads these two tables (static scan, `bsd/verify_db_integrity.py`)
Every mention in the repo's .py files (backups, venv, raw excluded):
- writer: `draft_v15.py:27, 32, 35` (exclusion_applied), `draft_v15.py:104, 105` (revision_log_draft15)
- one-shot migration: `migrate_draft15_rows.py:2, 5, 7, 10`
- the test that writes them: `test_draft_v15.py:1, 71, 77, 79, 80, 82, 83, 84`
- `test_spine.py:246` is a test NAME (`test_exclusion_applied`) on an in-memory DB, not a reader of the real table.

**No verdict or statistics script reads either table** (scanned: stats.py, grader.py, report.py, baselines.py, run_prolog.py, sanity_checks.py, core.py, placebo.py, placebo_ct.py, piotroski.py, gates.py, slice1b_rules.py, slice1b_report.py, v17_report.py, v18_report.py and every non-test m01/*.py). Limit: table names built at run time are not seen by a static scan.

## Integrity check
`python -m bsd.verify_db_integrity --out <json> [--compare <earlier json>]` asserts trial_log COUNT == 657 with its recorded content hash, asserts no verdict/statistics script reads the two audit tables, and fingerprints every table those scripts read (20 tables). Before: `bsd/integrity/before_t169u.json`; after: `bsd/integrity/after_t169u.json`.

Note on naming: the trial counter is `trial_log` in spine.db (657 rows). calib.db has a different table `test_log` (250 rows, read by stats.py:93 and :155); it is fingerprinted too, but it is not the 657 counter.

## Stopping it from happening again
Legacy tests now run against a temp COPY: `python -m bsd.guarded_run --db-copy <targets>` (no locked file edited). Running `run_tests.bat` directly still writes to the real spine.db; changing that needs an owner-approved edit of a hashed file.
