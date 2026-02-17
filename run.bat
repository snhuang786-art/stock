@echo off
cd /d "%~dp0"
echo Starting backend at http://localhost:8000/
python -m uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
pause
