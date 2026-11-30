@echo off
rem Test run for DRAFT spec v1.5 items 1 and 6. Production runs (run_slice0.bat) do NOT activate the draft.
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set CALIB_DRAFT_SPEC=%~dp0FROZEN_SPEC_DRAFT_v1.5.yaml
python test_draft_v15.py > draft_v15_test_log.txt 2>&1
set RC=%ERRORLEVEL%
type draft_v15_test_log.txt
if /i not "%~1"=="nopause" pause
exit /b %RC%
