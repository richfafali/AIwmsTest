@echo off
setlocal
title WMS Smart Testing Platform Launcher

REM ===== WMS Smart Testing Platform: start backend + frontend =====
REM Keep this file ASCII-only. Chinese text in a .bat can break cmd parsing.

set "PROJECT_ROOT=%~dp0.."
set "BACKEND_DIR=%PROJECT_ROOT%\backend"
set "FRONTEND_DIR=%PROJECT_ROOT%\frontend"

echo ============================================
echo   WMS Smart Testing Platform - Start
echo ============================================
echo.

if not exist "%BACKEND_DIR%\venv\Scripts\python.exe" goto :no_venv
if not exist "%FRONTEND_DIR%\package.json" goto :no_frontend

if not exist "%FRONTEND_DIR%\node_modules" (
    echo [INFO] node_modules not found, installing frontend dependencies...
    pushd "%FRONTEND_DIR%"
    call npm install
    popd
)

echo [1/3] Starting backend (FastAPI) on port 8181...
start "WMS-Backend" /d "%BACKEND_DIR%" cmd /k "venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8181"
echo       Backend: http://localhost:8181/docs

echo [2/3] Starting frontend (Vite) on port 5151...
start "WMS-Frontend" /d "%FRONTEND_DIR%" cmd /k "npm run dev"
echo       Frontend: http://localhost:5151

echo [3/3] Waiting for services...
ping -n 7 127.0.0.1 >nul
start "" http://localhost:5151

echo.
echo ============================================
echo   Services started.
echo   Frontend: http://localhost:5151
echo   Backend:  http://localhost:8181/docs
echo ============================================
echo Press any key to close this window (services keep running).
pause >nul
goto :eof

:no_venv
echo [ERROR] Backend venv not found: "%BACKEND_DIR%\venv"
echo         Create it first:
echo           cd backend
echo           python -m venv venv
echo           venv\Scripts\pip install -r requirements.txt
pause
goto :eof

:no_frontend
echo [ERROR] Frontend folder not found: "%FRONTEND_DIR%"
pause
goto :eof
