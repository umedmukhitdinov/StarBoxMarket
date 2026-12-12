@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -File setup.ps1
if errorlevel 1 exit /b 1
if not exist ".local\app.js" (
  pushd frontend
  node node_modules/rolldown/bin/cli.mjs preview.tsx --format es --file ../.local/app.js
  if errorlevel 1 exit /b 1
  popd
)
set "SB_PYTHON=python"
if exist "D:\Anaconda\python.exe" set "SB_PYTHON=D:\Anaconda\python.exe"
"%SB_PYTHON%" backend\local.py
pause
