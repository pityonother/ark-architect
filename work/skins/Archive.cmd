@echo off
setlocal
python -B "%~dp0..\..\tools\project_history.py"
if errorlevel 1 pause
