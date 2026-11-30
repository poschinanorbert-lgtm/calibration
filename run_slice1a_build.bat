@echo off
cd /d %~dp0
set PYTHONUTF8=1
python xbrl_items.py 2026-11-30 || exit /b 1
python ticker_recovery.py 2026-11-30 || exit /b 1
echo BUILD DONE
