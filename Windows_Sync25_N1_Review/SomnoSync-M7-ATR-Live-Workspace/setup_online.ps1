$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
& py -3.12 -c 'import sys; assert sys.version_info[:2] == (3,12)'
if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12 first' }
if (-not (Test-Path -LiteralPath '.venv-online')) { & py -3.12 -m venv .venv-online }
if ($LASTEXITCODE -ne 0) { throw 'Cannot create online environment' }
$taskPython = Join-Path $PSScriptRoot '.venv-online/Scripts/python.exe'
& $taskPython -c 'import sys; assert sys.version_info[:2] == (3,12)'
if ($LASTEXITCODE -ne 0) { throw 'Existing .venv-online must use Python 3.12' }
& $taskPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'pip upgrade failed' }
& $taskPython -m pip install --only-binary=:all: -r requirements-online.lock
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
& $taskPython -m offline_sleep --check
if ($LASTEXITCODE -ne 0) { throw 'Classifier dependency/model check failed' }
Write-Output 'Ready: powershell -ExecutionPolicy Bypass -File .\start_online.ps1'
