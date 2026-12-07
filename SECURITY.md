# Security policy

[English](SECURITY.md) | [Français](SECURITY_FR.md)

Enki controls a physical device in a household. Security and privacy take priority over convenience. This is a personal project, provided under Apache-2.0 without a support or response-time commitment.

## Supported scope

Report issues affecting the current reference version (v1.0.1) or the current main branch. There is no guaranteed maintenance period for older versions. External projects and the operating systems retain their own maintenance policies.

## Reporting vulnerabilities privately

Use the repository's [Security advisories](https://github.com/NaoplayCBI/enki-nabaztag/security/advisories) private vulnerability reporting form when it is available. If private reporting is unavailable, ask the maintainer to establish a confidential channel without disclosing vulnerability details publicly. Do not post exploits, credentials, personal deployment data or vulnerability details in public issues, discussions or pull requests.

Include the affected version or commit, relevant component, prerequisites, impact and reproducible steps in an isolated environment. Redact secrets and household information; use synthetic hostnames, addresses, identifiers and test data. Coordinate disclosure with the maintainer. Do not probe a real household installation without its owner's explicit permission.

## Deployment boundaries

- Never expose the Pi, Nabd, NabWeb, NabBlockly, local REST Gateway, TTS, PostgreSQL, or administrative interfaces directly to the Internet.
- The optional public mode exposes only the intended MCP and identity-provider routes through Caddy, with OAuth and explicit identity/role authorization. Review the firewall, TLS, local secret permissions and route allowlist before enabling it.
- Use the reference restricted SSH Native Adapter with verified audio/expression enabled. Do not silently fall back to the unauthenticated historical HTTP transport.
- The tested historical Pi installation uses an obsolete operating system. Network restrictions mitigate but do not eliminate its risks. LAN audio is not encrypted; the legacy web interfaces remain unauthenticated. Do not use the project as an emergency-alert or safety-critical system.
- A completed native command does not prove that the message was heard. An unknown outcome must not trigger an automatic retry. Respect sleep state and local disable controls.
- Enki does not implement household listening or microphone access. Avoid transmitting information recipients or bystanders should not hear.

See [ARCHITECTURE.md](ARCHITECTURE.md), [STARTUP.md](STARTUP.md) and [EXTERNAL_COMPONENTS.md](EXTERNAL_COMPONENTS.md) for the controls, reference environment and limitations. Third-party vulnerabilities should also be reported through the affected upstream project's security process.
