@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
set "PYTHONHOME="
set "OMP_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
if exist ".audio312\ok.txt" goto lib
".eeg4\Scripts\python.exe" -B watch_mix.py
goto end
:lib
".audio312\Scripts\python.exe" -B watch_mix.py --librosa
:end
pause
