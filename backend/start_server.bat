@echo off
REM Start EyesOnUs Backend Server
REM This script starts the FastAPI server for detection

echo.
echo ======================================
echo  EyesOnUs - Backend Server Starter
echo ======================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.9+ and add it to PATH
    pause
    exit /b 1
)

REM Check if we're in the right directory
if not exist "app\server.py" (
    echo ERROR: Could not find app\server.py
    echo Please run this script from the backend directory
    pause
    exit /b 1
)

echo.
echo Installing/checking dependencies...
pip install -q -r requirements.txt
if errorlevel 1 (
    echo ERROR: Failed to install dependencies
    pause
    exit /b 1
)

echo.
echo ======================================
echo  Starting FastAPI Server...
echo ======================================
echo.
echo Server will be available at: http://localhost:8000
echo API docs available at: http://localhost:8000/docs
echo.
echo Press Ctrl+C to stop the server
echo.

REM Start the server
python -m uvicorn app.server:app --host 0.0.0.0 --port 8000 --reload

pause
