@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
echo ARK Architect    /    HammerLab
echo.
if "%~1"=="" (
    "%~dp0HammerLab.exe" "%~dp0placements.sqlite" --run source --all --trace 366
    if errorlevel 1 goto :error
    "%~dp0HammerLab.exe" "%~dp0placements.sqlite" --run hall --trace 1682
    if errorlevel 1 goto :error
    pause
    exit /b 0
)
"%~dp0HammerLab.exe" "%~dp0placements.sqlite" %*
exit /b %errorlevel%
:error
echo Replay failed
pause
exit /b 1
