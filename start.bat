@echo off
setlocal
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" %*
if errorlevel 1 (
    echo.
    echo StudyFlow could not start. Read the message above and README.md.
    pause
    exit /b 1
)
endlocal
