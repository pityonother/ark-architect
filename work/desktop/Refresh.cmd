@echo off
setlocal
pushd "%~dp0..\.." || exit /b 1
python -B tools\desktop_build.py --refresh --library-only --install
set "result=%ERRORLEVEL%"
popd
if "%result%"=="0" (echo Resource catalog ready. Reopen ARK Architect.) else (echo No update applied. Check the log above.)
pause
exit /b %result%
