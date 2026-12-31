@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\pytest.exe" (
    echo [ERROR] Virtual environment not found. Please run setup_windows.bat first.
    pause
    exit /b 1
)

echo Running full A03 pytest test suite ...
".venv\Scripts\pytest.exe" -v
pause
