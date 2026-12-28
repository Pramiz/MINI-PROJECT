@echo off
cd /d "%~dp0"
call Setup.cmd
if errorlevel 1 goto end
.venv\Scripts\python.exe retrain.py
:end
pause
