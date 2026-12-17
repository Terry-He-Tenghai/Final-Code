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
if exist "%RUNTIME%" goto install
py -3.12 -c "import sys; assert sys.version_info[:2]==(3,12) and sys.maxsize>2**32" >nul 2>&1
if errorlevel 1 goto fallback
py -3.12 -m venv "%VENV%"
if errorlevel 1 goto fail
goto install
:fallback
python -c "import sys; assert sys.version_info[:2]==(3,12) and sys.maxsize>2**32" >nul 2>&1
if errorlevel 1 (
 echo Please install Python 3.12 x64.
 goto fail
)
python -m venv "%VENV%"
if errorlevel 1 goto fail
:install
if not exist "%RUNTIME%" goto fail
if not exist "win_libs\*.whl" goto network
echo Using bundled offline Python 3.12 x64 packages
"%RUNTIME%" -m pip install --disable-pip-version-check --no-index --only-binary=:all: --find-links=win_libs -r requirements-four.txt
if errorlevel 1 goto fail
goto installed
:network
echo Downloading packages from PyPI. Keep the computer online.
"%RUNTIME%" -m pip install --disable-pip-version-check --index-url https://pypi.org/simple --only-binary=:all: --timeout 160 --retries 6 -r requirements-four.txt
if errorlevel 1 goto fail
:installed
"%RUNTIME%" -m pip check
if errorlevel 1 goto fail
echo OK> ".eeg4\ready25.txt"
if defined EEG4_AUTO exit /b 0
echo EEG4 SETUP OK. Next run 02_Check.cmd.
echo.
pause
exit /b 0
:fail
echo.
echo EEG4 failed. See the error above and read START_HERE.txt.
if not defined EEG4_AUTO pause
exit /b 1
