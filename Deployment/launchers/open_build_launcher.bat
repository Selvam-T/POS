@echo off
setlocal
set "BUILD_PYTHON=%~dp0..\..\.venv\Scripts\python.exe"
if not exist "%BUILD_PYTHON%" (
  echo ERROR: Project .venv not found. See Deployment\README.md for setup.
  exit /b 1
)
"%BUILD_PYTHON%" -c "import PyQt5" >nul 2>&1
if errorlevel 1 (
  echo ERROR: PyQt5 is missing from .venv. Install the repository-root requirements.txt first.
  exit /b 1
)
"%BUILD_PYTHON%" "%~dp0..\build_launcher.py"
exit /b %errorlevel%
