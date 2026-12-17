@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title SomnoSync EEG4 v2.5 Max - EEG and stereo WAV
echo SomnoSync EEG4 v2.5 Max  /  脑电与双声道同步录音
pushd "%~dp0" || goto badpath
echo 当前目录
cd
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
set "PYTHONHOME="
set "OMP_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "RUNTIME=.\.eeg4\Scripts\python.exe"

echo [1/4] 正在检查解压后的项目文件
for %%F in ("check_four.py" "serve_four.py" "requirements-four.txt" "sync25_files.json" "SomnoSync-M7-ATR-Live-Workspace\frontEnd\dist\channels.js" "SomnoSync-M7-ATR-Live-Workspace\frontEnd\dist\m7.html" "SomnoSync-M7-ATR-Live-Workspace\backEnd\sleep_protocol\selected.py" "SomnoSync_M7_Live_ATR\M6_music_project\run_m7.py" "SomnoSync_M7_Max_Interface\SomnoSync_Receiver.maxpat") do (
    if not exist "%%~F" (
        echo 缺少文件 "%%~F"
        goto incomplete
    )
)
if exist "%RUNTIME%" if exist ".eeg4\ready25.txt" goto verify
if not exist ".\win_libs\*.whl" goto missinglibs
echo [2/4] 正在准备本地 Python 3.12 环境
if exist "%RUNTIME%" goto install
py -3.12 -c "import sys; assert sys.version_info[:2]==(3,12) and sys.maxsize>2**32" >nul 2>&1
if errorlevel 1 goto fallback
py -3.12 -m venv ".eeg4"
if errorlevel 1 goto envfail
goto install
:fallback
python -c "import sys; assert sys.version_info[:2]==(3,12) and sys.maxsize>2**32" >nul 2>&1
if errorlevel 1 goto needpython
python -m venv ".eeg4"
if errorlevel 1 goto envfail
:install
if not exist "%RUNTIME%" goto envfail
echo 正在安装随包提供的依赖，首次运行请稍候。
"%RUNTIME%" -m pip install --disable-pip-version-check --no-index --only-binary=:all: --find-links=".\win_libs" -r ".\requirements-four.txt"
if errorlevel 1 goto installfail
"%RUNTIME%" -m pip check
if errorlevel 1 goto installfail
echo OK> ".eeg4\ready25.txt"
:verify
echo [3/4] 运行离线自检，暂不采集脑电或播放音乐。
"%RUNTIME%" -B ".\check_four.py"
if errorlevel 1 goto checkfail
echo [4/4] 正在打开网页，请保留此窗口。
echo http://127.0.0.1:8012/m7.html?v=25
"%RUNTIME%" -B ".\serve_four.py"
if errorlevel 1 goto servefail
popd
exit /b 0
:badpath
echo 无法进入启动文件所在目录 "%~dp0"
echo 请将整个 ZIP 全部解压到本地可写文件夹，再运行 00_Run.cmd。
pause
exit /b 1
:missinglibs
echo 未找到 win_libs 下的离线安装文件。
:incomplete
echo 项目文件不完整。请右键原始 ZIP，选择“全部解压”，再打开解压后的文件夹。
echo 请勿直接在 ZIP 内运行，也不要单独拖出启动文件。
goto fail
:needpython
echo 未找到 64 位 Python 3.12，请检查 Python 安装。
goto fail
:envfail
echo 创建本地环境失败。请确认文件夹可写，并检查上方报错。
goto fail
:installfail
echo 离线依赖安装失败，请检查上方错误信息以及 win_libs 文件夹是否完整。
goto fail
:checkfail
echo 自检未通过，请查看上方第一处错误。
goto fail
:servefail
echo 网页服务启动失败，请查看上方的具体错误。
:fail
popd
pause
exit /b 1
