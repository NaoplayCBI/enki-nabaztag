# Enki Gateway — v1.0.1

The Gateway source is `gateway.py` in this directory; the MCP adapter is `mcp_server.py`. Use the repository root scripts for service lifecycle. The editable Python package provides environment metadata only; use the documented repository scripts, not a package console entry point.

- [Architecture / Architecture](../ARCHITECTURE.md) · [Français](../ARCHITECTURE_FR.md)
- [Operations / Exploitation](../STARTUP.md) · [Français](../STARTUP_FR.md)
- Reference environment: `.env.example`; actual `.env` and `.api-key` are local and ignored by Git.
- From the repository root: `bash test.sh` runs all three isolated test suites using the locked Gateway environment.
- From the repository root: `bash start.sh`, `bash status.sh`, `bash stop.sh`. Public mode is deployment-specific.

La Gateway expose six capacités physiques et une consultation d'état ; le serveur MCP délègue à son API REST locale. Le Native Adapter est installé séparément sur le Raspberry Pi. Voir les guides bilingues ci-dessus pour la configuration, les limites et la recette (262 tests, dont 178 Gateway/MCP et 71 Native Adapter).
