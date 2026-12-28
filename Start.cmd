@echo off
cd /d "%~dp0"
call Setup.cmd
if errorlevel 1 goto failed
.venv\Scripts\python.exe server.py
if not errorlevel 1 exit /b
:failed
echo Setup or server failed. Check Python 3.12 and the message above.
pause
