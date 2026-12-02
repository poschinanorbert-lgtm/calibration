@echo off
rem Runs every test suite on TEMP COPIES of spine.db and calib.db (python -m bsd.guarded_run --db-copy); the real databases stay
rem guarded read-only and the copies are deleted afterwards. Exit code nonzero if any suite fails. Log: run_tests_log.txt
rem Changed t172u (owner-approved edit of this hashed file, not a frozen-rule change). Previous version: run_tests.bat.bak_t172u
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set FAIL=0
set PY=python
if exist "%~dp0venv\Scripts\python.exe" set PY=%~dp0venv\Scripts\python.exe
echo ==== guarded run on DB copies: main suites ==== > run_tests_log.txt
"%PY%" -m bsd.guarded_run --db-copy test_spine.py test_slice1a.py test_slice1b.py test_ct.py test_v18.py test_governance.py m01.test_m01 m01.test_lw_sharpe m01.test_t114u m01.test_partition_guard m01.test_k1_cost m01.test_placebo_v2 m01.test_placebo_v21 m01.test_placebo_v22 m01.test_step4 m01.test_v23 bsd.test_bsd >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== guarded run on DB copies: test_draft_v15.py (draft active) ==== >> run_tests_log.txt
set CALIB_DRAFT_SPEC=%~dp0FROZEN_SPEC_DRAFT_v1.5.yaml
"%PY%" -m bsd.guarded_run --db-copy test_draft_v15.py >> run_tests_log.txt 2>&1 || set FAIL=1
set CALIB_DRAFT_SPEC=
findstr /b /c:"Ran " /c:"OK" /c:"FAILED" /c:"====" /c:"[guarded_run]" run_tests_log.txt
if "%FAIL%"=="1" (echo SOME SUITE FAILED) else (echo ALL SUITES PASSED)
exit /b %FAIL%