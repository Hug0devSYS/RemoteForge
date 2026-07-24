# RemoteForge

RemoteForge est une application Windows unifiée de téléassistance en réseau local.
Le même exécutable permet :

- d'afficher son code temporaire pour recevoir de l'aide ;
- de saisir le code d'un autre ordinateur pour apporter une assistance ;
- d'héberger un relais local intégré pour une démonstration ou un petit réseau ;
- de visualiser l'écran distant et de contrôler la souris et le clavier après autorisation.

## Principes de sécurité

RemoteForge ne comporte aucun accès caché ou permanent :

- chaque session utilise un code temporaire à six chiffres ;
- la personne devant le PC distant doit accepter la connexion ;
- aucune image ni commande n'est transmise avant cette acceptation ;
- un bouton local permet de couper immédiatement le partage ;
- le protocole autorise uniquement les événements souris et clavier documentés ;
- aucun shell, commande système, vol de mot de passe ou transfert de fichiers n'est fourni.

## Interface unifiée

Au lancement, la fenêtre affiche deux zones :

1. **Votre poste** : un code temporaire est généré automatiquement.
2. **Assistance distante** : saisissez le code affiché sur l'autre PC.

L'application contient aussi une page de contrôle distant en plein écran et un relais LAN intégré.

## Démarrage en mode Python

Sous PowerShell, depuis la racine du projet :

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\run-local-demo.ps1
```

Le script ouvre deux instances pour tester le scénario sur un seul PC.

### Test local

1. Dans la première instance, relevez le code dans **Votre poste**.
2. Dans la seconde, saisissez ce code dans **Assistance distante**.
3. Cliquez sur **Demander la connexion**.
4. Autorisez la demande dans la première instance.
5. Vérifiez l'affichage et le contrôle de la souris et du clavier.
6. Testez **Arrêter le partage** sur le PC assisté.

## Construire un seul exécutable

Version de diagnostic :

```powershell
.\scripts\build-executables.ps1 -Mode OneDir
.\scripts\test-release.ps1 -Mode OneDir
```

Version finale autonome :

```powershell
.\scripts\build-executables.ps1 -Mode OneFile
.\scripts\test-release.ps1 -Mode OneFile
```

Le fichier final est :

```text
dist\RemoteForge.exe
```

Chaque utilisateur lance exactement le même exécutable.

## Test entre deux PC du même réseau

Sur le PC qui héberge le relais :

- laissez **Héberger le relais local** activé ;
- notez l'adresse affichée dans le panneau latéral, par exemple `ws://192.168.1.25:8765` ;
- autorisez RemoteForge dans le pare-feu Windows uniquement sur les réseaux privés.

Sur le second PC :

- lancez le même `RemoteForge.exe` ;
- désactivez **Héberger le relais local** ;
- remplacez l'adresse du relais par celle du premier PC ;
- utilisez le code temporaire du poste à assister.

Les deux applications doivent utiliser le même relais pour qu'un code soit reconnu.

## Limite actuelle

Cette version est conçue pour un réseau local. Un fonctionnement comparable à AnyDesk sur Internet nécessitera un relais public accessible en `wss://`, un certificat TLS et un déploiement serveur permanent.

## Technologies

- Python
- CustomTkinter
- WebSocket
- MSS
- Pillow
- API Windows `user32`
- PyInstaller

## Auteur

Hugo Cournet — [Hug0devSYS](https://github.com/Hug0devSYS)
