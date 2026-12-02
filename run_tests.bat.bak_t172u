@echo off
rem Runs every test suite; exit code nonzero if any suite fails. Log: run_tests_log.txt
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set FAIL=0
echo ==== test_spine.py (frozen spec) ==== > run_tests_log.txt
python test_spine.py >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== test_draft_v15.py (draft active) ==== >> run_tests_log.txt
set CALIB_DRAFT_SPEC=%~dp0FROZEN_SPEC_DRAFT_v1.5.yaml
python test_draft_v15.py >> run_tests_log.txt 2>&1 || set FAIL=1
set CALIB_DRAFT_SPEC=
echo ==== test_slice1a.py ==== >> run_tests_log.txt
python test_slice1a.py >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== test_slice1b.py ==== >> run_tests_log.txt
python test_slice1b.py >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== test_ct.py ==== >> run_tests_log.txt
python test_ct.py >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== test_v18.py ==== >> run_tests_log.txt
python test_v18.py >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== test_governance.py ==== >> run_tests_log.txt
python test_governance.py >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== m01.test_m01 (M0.1) ==== >> run_tests_log.txt
python -m unittest -v m01.test_m01 >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== m01.test_lw_sharpe (t116u Wolf port) ==== >> run_tests_log.txt
python -m unittest -v m01.test_lw_sharpe >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== m01.test_t114u (t114u) ==== >> run_tests_log.txt
python -m unittest -v m01.test_t114u >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== m01.test_partition_guard (t123u partition guard) ==== >> run_tests_log.txt
python -m unittest -v m01.test_partition_guard >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== m01.test_k1_cost (t123u K1 cost) ==== >> run_tests_log.txt
python -m unittest -v m01.test_k1_cost >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== m01.test_placebo_v2 (t123u placebo machinery) ==== >> run_tests_log.txt
python -m unittest -v m01.test_placebo_v2 >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== m01.test_placebo_v21 (t127u v2.1 Holm) ==== >> run_tests_log.txt
python -m unittest -v m01.test_placebo_v21 >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== m01.test_placebo_v22 (t128u v2.2 NW+Holm) ==== >> run_tests_log.txt
python -m unittest -v m01.test_placebo_v22 >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== m01.test_step4 (t129u step 4) ==== >> run_tests_log.txt
python -m unittest -v m01.test_step4 >> run_tests_log.txt 2>&1 || set FAIL=1
echo ==== m01.test_v23 (t136u v2.3 DRAFT, synthetic) ==== >> run_tests_log.txt
python -m unittest -v m01.test_v23 >> run_tests_log.txt 2>&1 || set FAIL=1
findstr /b /c:"Ran " /c:"OK" /c:"FAILED" /c:"====" run_tests_log.txt
if "%FAIL%"=="1" (echo SOME SUITE FAILED) else (echo ALL SUITES PASSED)
exit /b %FAIL%
