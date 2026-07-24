[CmdletBinding()]
param(
    [switch]$SkipInstaller,
    [switch]$KeepBuildEnvironment
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$Root = Split-Path $PSScriptRoot -Parent
$BuildPython = Join-Path $Root ".buildvenv\Scripts\python.exe"
$ReleaseDirectory = Join-Path $Root "release"
$DistDirectory = Join-Path $Root "dist"
$Version = "0.3.1"

Set-Location $Root

function Write-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Find-Iscc {
    $Candidates = @(
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
    )

    foreach ($Candidate in $Candidates) {
        if ($Candidate -and (Test-Path $Candidate)) {
            return $Candidate
        }
    }

    $Command = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($Command) {
        return $Command.Source
    }

    return $null
}

Write-Host "RemoteForge Release Builder v$Version" -ForegroundColor Green
Write-Host "Ce script crée un exécutable portable et un installateur Windows." -ForegroundColor DarkGray

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Le lanceur Python 'py' est introuvable. Installe Python puis relance BUILD-RELEASE.cmd."
}

Write-Step "Détection de Python"
$PythonVersion = & py --version 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "Python est installé mais ne peut pas être lancé avec la commande 'py'."
}
Write-Host "Version détectée : $PythonVersion" -ForegroundColor DarkGray

Write-Step "Création de l'environnement de compilation"
if (-not (Test-Path $BuildPython)) {
    & py -m venv .buildvenv
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $BuildPython)) {
        throw "Impossible de créer l'environnement .buildvenv avec $PythonVersion."
    }
}

Write-Step "Installation des dépendances de build"
& $BuildPython -m pip install --upgrade pip setuptools wheel
& $BuildPython -m pip install -r .\requirements-build.txt

Write-Step "Nettoyage des anciens builds"
Remove-Item .\build, .\dist -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path $ReleaseDirectory -Force | Out-Null
Remove-Item (Join-Path $ReleaseDirectory "RemoteForge-Portable-*.exe") -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $ReleaseDirectory "RemoteForge-Setup-*.exe") -Force -ErrorAction SilentlyContinue

Write-Step "Compilation de RemoteForge.exe"
$PyInstallerArguments = @(
    "--noconfirm",
    "--clean",
    "--onefile",
    "--windowed",
    "--name", "RemoteForge",
    "--paths", $Root,
    "--collect-all", "customtkinter",
    "--hidden-import", "PIL._tkinter_finder",
    "--add-data", "$Root\relay\static;relay\static",
    "--icon", "$Root\assets\remoteforge.ico",
    "--version-file", "$Root\installer\version_info.txt",
    "$Root\remote_forge.py"
)

& $BuildPython -m PyInstaller @PyInstallerArguments
if ($LASTEXITCODE -ne 0) {
    throw "La compilation PyInstaller a échoué."
}

$BuiltExe = Join-Path $DistDirectory "RemoteForge.exe"
if (-not (Test-Path $BuiltExe)) {
    throw "Le fichier compilé RemoteForge.exe est introuvable."
}

$PortableExe = Join-Path $ReleaseDirectory "RemoteForge-Portable-$Version.exe"
Copy-Item $BuiltExe $PortableExe -Force

if (-not $SkipInstaller) {
    Write-Step "Recherche d'Inno Setup"
    $Iscc = Find-Iscc

    if (-not $Iscc) {
        if (Get-Command winget -ErrorAction SilentlyContinue) {
            Write-Host "Inno Setup n'est pas installé. Installation avec winget..." -ForegroundColor Yellow
            & winget install --id JRSoftware.InnoSetup -e -s winget --accept-package-agreements --accept-source-agreements
            $Iscc = Find-Iscc
        }
    }

    if (-not $Iscc) {
        throw "Inno Setup 6 est introuvable. Installe-le puis relance le script, ou utilise -SkipInstaller."
    }

    Write-Step "Création de l'installateur Windows"
    & $Iscc (Join-Path $Root "installer\RemoteForge.iss")
    if ($LASTEXITCODE -ne 0) {
        throw "La compilation de l'installateur Inno Setup a échoué."
    }
}

Write-Step "Calcul des empreintes SHA-256"
$ReleaseFiles = Get-ChildItem $ReleaseDirectory -Filter "*.exe" | Sort-Object Name
$HashesFile = Join-Path $ReleaseDirectory "SHA256SUMS.txt"
$HashLines = foreach ($File in $ReleaseFiles) {
    $Hash = Get-FileHash $File.FullName -Algorithm SHA256
    "$($Hash.Hash)  $($File.Name)"
}
$HashLines | Set-Content $HashesFile -Encoding ASCII

Write-Host ""
Write-Host "BUILD TERMINÉ" -ForegroundColor Green
Write-Host "Fichiers à distribuer :" -ForegroundColor Green
$ReleaseFiles | Select-Object Name, @{Name="Taille (Mo)";Expression={[math]::Round($_.Length / 1MB, 2)}} | Format-Table -AutoSize
Write-Host "Empreintes : $HashesFile" -ForegroundColor DarkGray

if (-not $KeepBuildEnvironment) {
    Write-Host "L'environnement .buildvenv est conservé pour accélérer les prochains builds." -ForegroundColor DarkGray
}
