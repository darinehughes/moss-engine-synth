@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\create_shortcut.ps1"
if errorlevel 1 (
  echo MES shortcut could not be created. Launch MES.cmd remains available.
  pause
) else (
  echo Created Moss Engine Synth.lnk next to the application.
)
