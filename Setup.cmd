@echo off
setlocal
cd /d "%~dp0"
if exist .venv\Scripts\python.exe goto packages
py -3.12 -m venv .venv
if errorlevel 1 python -m venv .venv
if errorlevel 1 exit /b 1
:packages
set "PY=.venv\Scripts\python.exe"
if exist .venv\ready2.txt goto done
set "FLAVOR=cpu"
nvidia-smi >nul 2>&1
if not errorlevel 1 set "FLAVOR=cu126"
echo Setting up PyTorch %FLAVOR%. First installation requires internet.
"%PY%" -m pip install torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/%FLAVOR%
if errorlevel 1 exit /b 1
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
echo ready>.venv\ready2.txt
:done
"%PY%" -c "import torch,torchvision;print('Training device:',torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"
exit /b %errorlevel%
