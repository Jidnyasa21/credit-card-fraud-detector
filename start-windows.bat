@echo off
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
    py -3 app.py
) else (
    where python >nul 2>nul
    if not errorlevel 1 (
        python app.py
    ) else (
        echo Python 3.10 or later is required.
        pause
        exit /b 1
    )
)
if errorlevel 1 pause
