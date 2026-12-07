# Enki Gateway — v1.0.1

[English](README.md) | [Français](README_FR.md)

Le code source de la Gateway se trouve dans `gateway.py` et celui de l’adaptateur MCP dans `mcp_server.py`, dans ce répertoire. Utiliser les scripts à la racine du dépôt pour gérer les services. Le paquet Python installé en mode éditable fournit uniquement les métadonnées de l’environnement. Lancer les services avec les scripts documentés du dépôt.

- [Architecture](../ARCHITECTURE_FR.md)
- [Exploitation](../STARTUP_FR.md)
- Configuration de référence : `.env.example`. Les fichiers `.env` et `.api-key` réels restent locaux et sont ignorés par Git.
- Depuis la racine du dépôt, `bash test.sh` exécute les trois suites isolées avec l’environnement verrouillé de la Gateway.
- Depuis la racine du dépôt, utiliser `bash start.sh`, `bash status.sh` et `bash stop.sh`. Le mode public dépend du déploiement.

La Gateway expose six capacités physiques et une consultation de l’état en lecture seule. Le serveur MCP délègue à son API REST locale. Le Native Adapter est installé séparément sur le Raspberry Pi. Les guides ci-dessus décrivent la configuration, les limites et la qualification (262 tests, dont 178 Gateway/MCP et 71 Native Adapter).
