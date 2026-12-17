@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
set "PYTHONHOME="
set arg=
if not "%~1"=="" set arg="%~f1"
if exist ".audio312\ok.txt" goto librosa
echo Offline mode - SciPy. Run 06_Setup_Librosa.cmd once online to switch to librosa.
if not exist ".eeg4\Scripts\python.exe" goto missing
".eeg4\Scripts\python.exe" -B analyze_sync.py %arg%
goto done
:librosa
".audio312\Scripts\python.exe" -B analyze_sync.py --librosa %arg%
goto done
:missing
echo Please run 00_Run.cmd once first.
goto end
:done
if errorlevel 1 goto end
start "" explorer.exe "%~dp0Analysis"
:end
pause
