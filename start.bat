@echo off
setlocal EnableExtensions
title phxxblog launcher
cd /d "%~dp0"

echo ============================================
echo   phxxblog launcher
echo ============================================
echo.

if not exist "backend\.venv\Scripts\python.exe" (
    echo [ERROR] Backend virtual environment not found.
    echo Please run these commands first:
    echo     cd backend
    echo     python -m venv .venv
    echo     .venv\Scripts\python.exe -m pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

"backend\.venv\Scripts\python.exe" --version >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Backend virtual environment is broken.
    echo The Python interpreter that created it no longer exists.
    echo Rebuild it with:
    echo     cd backend
    echo     rmdir /s /q .venv
    echo     python -m venv .venv
    echo     .venv\Scripts\python.exe -m pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

if not exist "frontend\node_modules" (
    echo [ERROR] Frontend dependencies not found.
    echo Please run:  cd frontend  ^&^&  npm install
    echo.
    pause
    exit /b 1
)

if not exist "backend\.env" (
    copy "backend\.env.example" "backend\.env" >nul
    echo [HINT] backend\.env has been created.
    echo Edit it to set your MySQL password, then run this script again.
    echo.
    pause
    exit /b 1
)

netstat -ano | findstr LISTENING | findstr ":8000" >nul && echo [HINT] port 8000 already in use
netstat -ano | findstr LISTENING | findstr ":5173" >nul && echo [HINT] port 5173 already in use
echo.

echo Starting backend  http://127.0.0.1:8000 ...
start "phxxblog-backend" /d "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000"

echo Starting frontend http://localhost:5173 ...
start "phxxblog-frontend" /d "%~dp0frontend" cmd /k "npm.cmd run dev"

echo.
echo Waiting for services...
timeout /t 5 /nobreak >nul

echo Status:
netstat -ano | findstr LISTENING | findstr ":8000" >nul && echo   [OK] backend  http://127.0.0.1:8000/docs || echo   [FAIL] backend did not start
netstat -ano | findstr LISTENING | findstr ":5173" >nul && echo   [OK] frontend http://localhost:5173 || echo   [FAIL] frontend did not start
echo.

start "" http://localhost:5173
echo URLs:
echo   Blog:     http://localhost:5173
echo   Admin:    http://localhost:5173/#/admin
echo   API docs: http://127.0.0.1:8000/docs
echo.
endlocal
pause
