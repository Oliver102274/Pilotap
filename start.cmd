@echo off
REM ============================================================
REM  ApplyPilot AI - one-click Windows launcher
REM  Starts the FastAPI backend, the demo employer site and the
REM  React frontend, then opens the dashboard.
REM ============================================================

cd /d "%~dp0"

echo.
echo  ==========================================================
echo    ApplyPilot AI - Autonomous Career Copilot
echo  ==========================================================
echo.
echo   Dashboard      : http://127.0.0.1:5173
echo   Demo employer  : http://127.0.0.1:8080
echo   Backend API    : http://127.0.0.1:8000
echo   Extension      : load the "extension" folder at chrome://extensions
echo.
echo  ==========================================================
echo.

REM --- locate python ---------------------------------------------------
set PY=
where python >nul 2>&1 && set PY=python
if not defined PY (
  where py >nul 2>&1 && set PY=py
)
if not defined PY (
  echo [ERROR] Python was not found on PATH.
  echo         Install Python 3.11+ and re-run this file.
  pause
  exit /b 1
)

REM --- locate npm ------------------------------------------------------
set NPM=
where npm >nul 2>&1 && set NPM=npm
if not defined NPM (
  echo [ERROR] npm was not found on PATH.
  echo         Install Node.js 18+ and re-run this file.
  pause
  exit /b 1
)

REM --- check backend dependencies --------------------------------------
echo [1/4] Checking backend dependencies...
%PY% -c "import fastapi, uvicorn, fitz, reportlab, apscheduler" >nul 2>&1
if errorlevel 1 (
  echo       Installing backend requirements, this takes a minute...
  %PY% -m pip install -r backend\requirements.txt
  if errorlevel 1 (
    echo [ERROR] Could not install the backend requirements.
    pause
    exit /b 1
  )
)
echo       Backend dependencies are ready.

REM --- free the ports we need -----------------------------------------
echo [2/4] Starting the backend on port 8000...
start "ApplyPilot - Backend API" cmd /k "cd /d "%~dp0backend" && %PY% -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

timeout /t 2 /nobreak >nul

echo [3/4] Starting the demo employer application site on port 8080...
start "ApplyPilot - Demo Employer Site" cmd /k "cd /d "%~dp0" && %PY% -m http.server 8080 --directory demo"

timeout /t 1 /nobreak >nul

echo [4/4] Starting the frontend dashboard on port 5173...
start "ApplyPilot - Frontend Dashboard" cmd /k "cd /d "%~dp0frontend" && %NPM% run dev"

timeout /t 6 /nobreak >noblank >nul
start "" http://127.0.0.1:5173

echo.
echo  ==========================================================
echo    ApplyPilot AI is starting.
echo.
echo    1. Dashboard      http://127.0.0.1:5173
echo    2. Demo employer  http://127.0.0.1:8080
echo    3. Extension      chrome://extensions -^> Developer mode
echo                      -^> Load unpacked -^> select the "extension" folder
echo.
echo    In the dashboard press "Load Demo Student Profile", then
echo    "Search Now", to run the discovery agent.
echo.
echo    Close each console window to stop that service.
echo  ==========================================================
echo.

pause
