@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-backend.ps1" %*
if errorlevel 1 (
    echo.
    echo StudyFlow could not start. See the error above and README.md.
    pause
    exit /b 1
)
endlocal
