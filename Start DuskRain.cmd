@echo off
setlocal
title DuskRain Local Preview
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\sync-personal-page.ps1"
if errorlevel 1 (
  pause
  exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\serve-static.ps1" -Root "%~dp0site" -Port 8787
if errorlevel 1 pause
