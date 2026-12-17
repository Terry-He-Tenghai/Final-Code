@echo off
setlocal
cd /d "%~dp0SomnoSync_M7_Max_Interface"
if errorlevel 1 goto fail
echo Requires Max installed on this PC with .maxpat associated.
echo Turn the device volume down. Close other UDP 9000 receivers first.
if not exist "SomnoSync_Audio_Engine.maxpat" goto fail
if not exist "SomnoSync_Receiver.maxpat" goto fail
start "" "SomnoSync_Audio_Engine.maxpat"
if errorlevel 1 goto fail
timeout /t 2 /nobreak >nul
start "" "SomnoSync_Receiver.maxpat"
if errorlevel 1 goto fail
exit /b 0
:fail
echo Please open the two v2.5 patches directly from Max. See START_HERE.txt.
pause
exit /b 1
