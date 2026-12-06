$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (!(Test-Path .venv\Scripts\python.exe)) { py -3.11 -m venv .venv; if ($LASTEXITCODE) { throw 'venv creation failed' } }
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
Write-Host 'Install Ollama and required models separately. See docs/installation.md.'
