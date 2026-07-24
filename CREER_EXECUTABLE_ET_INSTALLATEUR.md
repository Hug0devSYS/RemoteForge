# Créer RemoteForge.exe et l'installateur Windows

## Résultat attendu

Le build crée dans le dossier `release` :

```text
RemoteForge-Portable-0.3.1.exe
RemoteForge-Setup-0.3.1.exe
SHA256SUMS.txt
```

- **Portable** : se lance directement, sans installation.
- **Setup** : installe RemoteForge dans `Program Files`, crée les raccourcis et ajoute un désinstalleur Windows.
- Sur le PC destinataire, **Python, VS Code et les sources ne sont pas nécessaires**.

## Première compilation

1. Extraire le projet sur un PC Windows 10/11 64 bits.
2. Vérifier que Python 3.12 ou 3.13 est installé.
3. Double-cliquer sur :

```text
BUILD-RELEASE.cmd
```

Le script crée son propre environnement de compilation, installe PyInstaller et peut installer Inno Setup automatiquement avec `winget`.

## Distribution

Envoie uniquement :

```text
release\RemoteForge-Setup-0.3.1.exe
```

La personne double-clique sur le programme d'installation, puis lance RemoteForge depuis le menu Démarrer.

Pour une utilisation sans installation, envoie :

```text
release\RemoteForge-Portable-0.3.1.exe
```

## Vérification

Le fichier `SHA256SUMS.txt` contient l'empreinte SHA-256 de chaque exécutable.

Exemple de vérification sur un autre PC :

```powershell
Get-FileHash .\RemoteForge-Setup-0.3.1.exe -Algorithm SHA256
```

## GitHub Release

Ne place pas les exécutables dans les fichiers normaux du dépôt.

1. Publier le code source sur GitHub.
2. Ouvrir **Releases**.
3. Créer la version `v0.3.1`.
4. Ajouter :
   - `RemoteForge-Setup-0.3.1.exe`
   - `RemoteForge-Portable-0.3.1.exe`
   - `SHA256SUMS.txt`

## Avertissement SmartScreen

Un exécutable non signé et encore peu téléchargé peut afficher un avertissement Windows SmartScreen.
Ce comportement ne signifie pas automatiquement que l'application est malveillante.

Pour une distribution publique professionnelle, il faut signer chaque nouvelle version avec
un certificat ou un service de signature de code reconnu.
