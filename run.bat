@echo off
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py) || (set PY=python)
echo Installing the required packages (first run only)...
%PY% -m pip install -q -r requirements.txt
echo.
echo Checking the database connection...
%PY% check_connection.py
if errorlevel 1 (echo. & echo Fix the problem above, then run this file again. & pause & exit /b 1)
echo.
echo Starting the Experiment Logbook at http://127.0.0.1:5000  (close this window to stop it)
start "" http://127.0.0.1:5000
%PY% app.py
pause
