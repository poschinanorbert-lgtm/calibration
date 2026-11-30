@echo off
rem Zipped backups of spine.db and calib.db into backups\, keeping the last 7 of each. Not scheduled.
cd /d "%~dp0"
python backup_db.py
exit /b %ERRORLEVEL%
