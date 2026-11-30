@echo off
rem Slice 0 data spine: fetch (cached, immutable raw snapshots), KO re-fetch hash check, then tests. "run_slice0.bat nopause" for unattended runs.
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set LOG=slice0_log.txt
echo ==== slice0 run %DATE% %TIME% ==== > %LOG%
echo [fetch_spine]
python fetch_spine.py >> %LOG% 2>&1
if errorlevel 1 goto fail_fetch
echo [refetch KO]
python fetch_spine.py --refetch-check KO >> %LOG% 2>&1
if errorlevel 1 goto fail_fetch
echo [test_spine]
python test_spine.py >> %LOG% 2>&1
if errorlevel 1 goto fail_test
echo ==== ALL PASSED %DATE% %TIME% ==== >> %LOG%
type %LOG%
if /i not "%~1"=="nopause" pause
exit /b 0
:fail_fetch
echo FAILED at fetch_spine >> %LOG%
goto end_fail
:fail_test
echo TESTS FAILED - see slice0_log.txt >> %LOG%
:end_fail
type %LOG%
if /i not "%~1"=="nopause" pause
exit /b 1
