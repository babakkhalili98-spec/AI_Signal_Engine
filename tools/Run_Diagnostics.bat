@echo off
setlocal
title AI Signal Engine - Diagnostics
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0AI_Engine_Inspector.ps1" -ProjectRoot "%~dp0.."
echo.
echo Diagnostic finished. Reports are saved in the reports folder.
pause
endlocal
