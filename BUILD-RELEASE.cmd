@echo off
setlocal
cd /d "%~dp0"
title RemoteForge Release Builder
echo.
echo ============================================
echo       REMOTEFORGE - BUILD DE LA RELEASE
echo ============================================
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\scripts\build-release.ps1"
set EXIT_CODE=%ERRORLEVEL%
echo.
if not "%EXIT_CODE%"=="0" (
    echo Le build a echoue. Lis le message ci-dessus.
) else (
    echo Les fichiers sont disponibles dans le dossier release.
    explorer.exe ".\release"
)
echo.
pause
exit /b %EXIT_CODE%
