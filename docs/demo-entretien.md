# Démonstration RemoteForge en entretien

## Pitch

> RemoteForge est une application autonome de téléassistance Windows. Le même exécutable permet de recevoir ou d'apporter une assistance. Les sessions utilisent un code temporaire et l'utilisateur distant doit accepter explicitement avant le partage d'écran et le contrôle.

## Démonstration

1. Ouvrir deux instances de `RemoteForge.exe`.
2. Montrer le code temporaire de la première instance.
3. Le saisir dans la seconde.
4. Montrer que l'écran reste inaccessible avant consentement.
5. Autoriser localement.
6. Démontrer l'affichage, la souris et le clavier.
7. Couper la session depuis le PC assisté.

## Points techniques à expliquer

- séparation logique hôte, technicien et relais malgré un client unifié ;
- WebSocket pour les échanges temps réel ;
- capture MSS et images PNG ;
- événements souris/clavier filtrés par liste blanche ;
- absence d'accès permanent et de fonctions cachées ;
- PyInstaller pour produire un seul exécutable Windows ;
- nécessité d'un relais public TLS pour une utilisation Internet.
