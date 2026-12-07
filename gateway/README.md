# Enki Gateway — v1.0.1

[English](README.md) | [Français](README_FR.md)

The Gateway source is `gateway.py` in this directory; the MCP adapter is `mcp_server.py`. Use the repository root scripts for service lifecycle. The editable Python package provides environment metadata only; use the documented repository scripts, not a package console entry point.

- [Architecture](../ARCHITECTURE.md)
- [Operations](../STARTUP.md)
- Reference environment: `.env.example`; actual `.env` and `.api-key` are local and ignored by Git.
- From the repository root: `bash test.sh` runs all three isolated test suites using the locked Gateway environment.
- From the repository root: `bash start.sh`, `bash status.sh`, `bash stop.sh`. Public mode is deployment-specific.

The Gateway exposes six physical capabilities and a read-only state query. The MCP server delegates to its local REST API. The Native Adapter is installed separately on the Raspberry Pi. The guides above cover configuration, limitations and qualification (262 tests, including 178 Gateway/MCP and 71 Native Adapter tests).
