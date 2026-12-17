@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0SomnoSync-M7-ATR-Live-Workspace\backEnd"
if not exist "protocol_data" (
    echo Please start a recording or a Max test first.
    pause
    exit /b 1
)
start "" explorer.exe "%CD%\protocol_data"
