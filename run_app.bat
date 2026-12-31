@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\streamlit.exe" (
    echo [INFO] Virtual environment not found. Running setup_windows.bat first...
    call setup_windows.bat
    if errorlevel 1 exit /b 1
)

echo Starting A03 Streamlit Web UI on http://localhost:8501 ...
".venv\Scripts\streamlit.exe" run streamlit_app.py
pause
