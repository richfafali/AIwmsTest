@echo off
setlocal
title Stop WMS Smart Testing Platform

REM ===== WMS Smart Testing Platform: stop all services =====
REM Keep this file ASCII-only. Chinese text in a .bat can break cmd parsing.

echo ===== Stopping services =====

call :kill_port 8000
call :kill_port 5173

where docker >nul 2>&1
if not errorlevel 1 (
    cd /d "%~dp0"
    docker compose -f docker-compose.yml down >nul 2>&1
    echo MySQL container stopped.
)

echo.
echo All services stopped.
pause
goto :eof

:kill_port
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%~1 " ^| findstr "LISTENING"') do taskkill /pid %%a /f >nul 2>&1
echo Port %~1 stopped.
goto :eof
