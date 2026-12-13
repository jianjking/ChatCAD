@echo off
setlocal
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" (
  echo Missing backend virtual environment. Follow README.md installation steps.
  pause
  exit /b 1
)
"backend\.venv\Scripts\python.exe" "scripts\launch.py"
if errorlevel 1 (
  pause
  exit /b 1
)
