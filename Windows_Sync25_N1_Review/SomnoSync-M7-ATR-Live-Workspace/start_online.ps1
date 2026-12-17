$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$taskPython = if ($env:EEG_ONLINE_PYTHON) { $env:EEG_ONLINE_PYTHON } else { Join-Path $PSScriptRoot '.venv-online/Scripts/python.exe' }
if (-not (Test-Path -LiteralPath $taskPython)) { throw 'Run setup_online.ps1 or set EEG_ONLINE_PYTHON to an existing online Python executable.' }
if (-not (Test-Path -LiteralPath 'frontEnd/dist/index.html')) { throw 'Missing built web assets; use the complete clean package.' }
$env:OMP_NUM_THREADS='2'; $env:OPENBLAS_NUM_THREADS='2'; $env:MKL_NUM_THREADS='2'
& $taskPython -m offline_sleep --check
if ($LASTEXITCODE -ne 0) { throw 'Online environment/model check failed' }
Write-Output 'Open http://127.0.0.1:8010/'
Set-Location -LiteralPath (Join-Path $PSScriptRoot 'backEnd')
& $taskPython -m uvicorn sleep_protocol.standalone:app --host 127.0.0.1 --port 8010
if ($LASTEXITCODE -ne 0) { throw 'Online server exited with an error' }
