@echo off
setlocal
title DuskRain Local Preview
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\serve-static.ps1" -Root "%~dp0site" -Port 8787
if errorlevel 1 pause

