@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
set "PYTHONHOME="
echo Optional online installation. Uses a separate audio analysis environment.
if not exist ".eeg4\Scripts\python.exe" goto first
if not exist ".audio312\Scripts\python.exe" ".eeg4\Scripts\python.exe" -m venv ".audio312"
if errorlevel 1 goto fail
set "AR=.audio312\Scripts\python.exe"
if not exist "win_libs\*.whl" goto online
"%AR%" -m pip install --disable-pip-version-check --only-binary=:all: --no-index --find-links=win_libs numpy==2.2.6 scipy==1.15.3 soundfile==0.13.1 scikit-learn==1.7.2
if errorlevel 1 goto fail
:online
"%AR%" -m pip install --disable-pip-version-check --only-binary=:all: --index-url https://pypi.org/simple --timeout 160 --retries 5 librosa==0.11.0 numpy==2.2.6 scipy==1.15.3 soundfile==0.13.1 scikit-learn==1.7.2
if errorlevel 1 goto fail
"%AR%" -m pip check
if errorlevel 1 goto fail
"%AR%" -B validation\check_librosa.py
if errorlevel 1 goto fail
echo OK> ".audio312\ok.txt"
echo Ready - use 05_Analyze.cmd
goto end
:first
echo Run 00_Run.cmd first.
goto end
:fail
echo Setup failed. Offline analysis is still available.
:end
pause
