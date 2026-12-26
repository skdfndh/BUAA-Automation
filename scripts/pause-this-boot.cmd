@echo off
setlocal
set PYTHONUTF8=1
if not "%~1"=="" set "AUTOBOYA_HOME=%~1"
cd /d "%~dp0.."
".venv\Scripts\python.exe" -m autoboya pause-this-boot
if errorlevel 1 echo Pause did not finish; check the message above.
echo.
pause
