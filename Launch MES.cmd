@echo off
cd /d "%~dp0"
python mes.py
if errorlevel 1 (
  echo MES could not start. Check the Python and dependency notes in README.txt.
  pause
)
