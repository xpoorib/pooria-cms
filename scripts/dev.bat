@echo off
REM Development server launcher for POORIA CMS (Windows).
setlocal
cd /d "%~dp0\.."

if not exist ".venv" (
  echo Creating virtual environment...
  python -m venv .venv
)
call .venv\Scripts\activate.bat
pip install -q -e ".[dev]" 2>nul

uvicorn app.main:create_app --factory --reload --app-dir backend --host 0.0.0.0 --port 8000
endlocal
