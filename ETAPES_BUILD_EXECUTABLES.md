# Étapes de compilation

## 1. Test Python

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\run-local-demo.ps1
```

## 2. Tests automatisés

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## 3. Build diagnostic

```powershell
.\scripts\build-executables.ps1 -Mode OneDir -Console
.\scripts\test-release.ps1 -Mode OneDir
```

## 4. Build final

```powershell
.\scripts\build-executables.ps1 -Mode OneFile
.\scripts\test-release.ps1 -Mode OneFile
```

Résultat : `dist\RemoteForge.exe`.
