@echo off
title Mandi Mitra Launcher
echo Starting Mandi Mitra Backend (FastAPI on http://127.0.0.1:8000)...
start "Mandi Mitra Backend" cmd /k "cd /d "%~dp0backend" && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

timeout /t 3 /nobreak >nul

echo Starting Mandi Mitra Frontend (Vite on http://localhost:5173)...
start "Mandi Mitra Frontend" cmd /k "cd /d "%~dp0frontend" && npm.cmd run dev -- --port 5173"

echo.
echo Both servers started! Open http://localhost:5173 in your browser.
pause
