[CmdletBinding()]
param(
    [ValidateSet("OneDir", "OneFile")]
    [string]$Mode = "OneDir"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root

$App = if ($Mode -eq "OneFile") {
    Join-Path $Root "dist\RemoteForge.exe"
} else {
    Join-Path $Root "dist\RemoteForge\RemoteForge.exe"
}

if (-not (Test-Path $App)) {
    throw "Exécutable absent : $App. Lancez d'abord build-executables.ps1."
}

Start-Process $App
Start-Sleep -Seconds 2
Start-Process $App
Write-Host "Deux instances RemoteForge ont été ouvertes pour le test local." -ForegroundColor Green
