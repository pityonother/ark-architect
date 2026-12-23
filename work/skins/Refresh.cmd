@echo off
setlocal
pushd "%~dp0..\..\work" || exit /b 1
python -B skins\rebuild.py --install --browser-test
set "status=%ERRORLEVEL%"
popd
if not "%status%"=="0" echo Refresh failed. Review the log above.
pause
exit /b %status%
