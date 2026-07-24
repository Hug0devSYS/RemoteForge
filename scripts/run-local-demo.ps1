$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    py -m venv .venv
}

$Python = Join-Path $Root ".venv\Scripts\python.exe"
& $Python -m pip install --upgrade pip
& $Python -m pip install -r .\requirements.txt

Start-Process $Python -ArgumentList "`"$Root\remote_forge.py`""
Start-Sleep -Seconds 2
Start-Process $Python -ArgumentList "`"$Root\remote_forge.py`""
Write-Host "Deux instances unifiées ont été lancées." -ForegroundColor Green
