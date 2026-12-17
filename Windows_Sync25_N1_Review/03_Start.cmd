@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
set "OMP_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "VENV=.eeg4"
set "RUNTIME=.eeg4\Scripts\python.exe"
if not exist "%RUNTIME%" (
 echo Please run 01_Setup.cmd first.
 goto fail
)
"%RUNTIME%" -B serve_four.py
if errorlevel 1 goto fail
echo.
pause
exit /b 0
:fail
echo.
echo EEG4 failed. See the error above and read START_HERE.txt.
pause
exit /b 1
