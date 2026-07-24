# Architecture RemoteForge unifiée

```mermaid
flowchart LR
    A[RemoteForge.exe - PC assisté] <-->|WebSocket + code temporaire| R[Relais intégré ou serveur central]
    B[RemoteForge.exe - Technicien] <-->|WebSocket + code temporaire| R
    A --> C[Consentement local obligatoire]
    C --> D[Capture écran]
    B --> E[Affichage distant]
    B --> F[Événements souris/clavier restreints]
    F --> A
```

Le même exécutable contient les rôles hôte et technicien. Le relais intégré facilite les tests LAN. Pour Internet, le relais doit être déployé sur un serveur public avec TLS.
