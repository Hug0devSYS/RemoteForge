$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$Python = Join-Path $Root ".venv\Scripts\python.exe"
Set-Location $Root

if (-not (Test-Path $Python)) {
    py -m venv .venv
}

& $Python -m pip install --upgrade pip
& $Python -m pip install -r .\requirements.txt
& $Python .\remote_forge.py
