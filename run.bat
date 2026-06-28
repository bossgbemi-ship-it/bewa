@echo off
cd /d "%~dp0"
if not exist ".venv" python -m venv .venv
call .venv\Scripts\activate.bat
pip install -q --upgrade pip
pip install -q -r requirements.txt
echo.
echo Bewa running -^> http://127.0.0.1:8000  (Ctrl+C to stop)
echo.
uvicorn backend.main:app --host 127.0.0.1 --port 8000
