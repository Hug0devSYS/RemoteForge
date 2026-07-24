[CmdletBinding()]
param(
    [ValidateSet("OneDir", "OneFile")]
    [string]$Mode = "OneDir",
    [switch]$Console
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$Python = Join-Path $Root ".buildvenv\Scripts\python.exe"
Set-Location $Root

if (-not (Test-Path $Python)) {
    py -m venv .buildvenv
}

& $Python -m pip install --upgrade pip setuptools wheel
& $Python -m pip install -r .\requirements-build.txt

Remove-Item .\build, .\dist -Recurse -Force -ErrorAction SilentlyContinue

$BundleFlag = if ($Mode -eq "OneFile") { "--onefile" } else { "--onedir" }
$WindowFlag = if ($Console) { "--console" } else { "--windowed" }
$IconArgs = @()
if (Test-Path ".\assets\remoteforge.ico") {
    $IconArgs = @("--icon", ".\assets\remoteforge.ico")
}

$Arguments = @(
    "--noconfirm", "--clean", $BundleFlag, $WindowFlag,
    "--name", "RemoteForge",
    "--paths", $Root,
    "--collect-all", "customtkinter",
    "--hidden-import", "PIL._tkinter_finder",
    "--add-data", ".\relay\static;relay\static"
) + $IconArgs + @(".\remote_forge.py")

Write-Host "Construction de l'application unifiée RemoteForge..." -ForegroundColor Cyan
& $Python -m PyInstaller @Arguments

Write-Host ""
Write-Host "Build terminé dans : $Root\dist" -ForegroundColor Green
Write-Host "Mode utilisé : $Mode" -ForegroundColor Green
