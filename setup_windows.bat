@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo  A03 Campus Emergency Routing Simulator - Windows Setup
echo ============================================================

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python was not found on PATH.
    echo Please install Python 3.12 from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during installation.
    pause
    exit /b 1
)

python --version
if not exist ".venv" (
    echo Creating virtual environment in .venv ...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create .venv
        pause
        exit /b 1
    )
)

echo Upgrading pip and installing dependencies ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Dependency installation failed. Check your internet connection for first-time install.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -m pip install -e . --no-deps
if errorlevel 1 (
    echo [ERROR] Package install failed.
    pause
    exit /b 1
)

echo.
echo [SUCCESS] Setup complete! You can now double-click run_app.bat or run_tests.bat.
pause
