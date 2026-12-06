# Security policy / Politique de sécurité

Enki controls a physical device in a household. Security and privacy take priority over convenience. This is a personal project, provided under Apache-2.0 without a support or response-time commitment.

## Supported scope

Report issues affecting the current reference version (v0.9.0 Reliability) or the current main branch. There is no guaranteed maintenance period for older versions. External projects and the operating systems retain their own maintenance policies.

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

---

## Français

Le périmètre de signalement est la version de référence v0.9.0 ou la branche main actuelle, sans engagement de maintenance des anciennes versions ni délai de réponse garanti.

Utiliser le [signalement privé des vulnérabilités](https://github.com/NaoplayCBI/enki-nabaztag/security/advisories) lorsqu'il est disponible. Sinon, demander au mainteneur un canal confidentiel sans publier de détails techniques. Indiquer version, composant, prérequis, impact et reproduction isolée. Ne jamais joindre de secrets, de données personnelles, de jetons, d'adresses réelles ou de détails exploitables dans une issue publique. Ne pas tester une installation domestique sans autorisation explicite.

Ne pas exposer directement les services internes ou le Raspberry Pi à Internet. Le mode HTTPS est facultatif et repose sur un filtrage explicite des routes et une autorisation OAuth. Le transport natif vérifié est recommandé ; aucun repli automatique ni rejeu en cas de résultat incertain. L'ancien OS du Pi, le trafic audio LAN non chiffré et les interfaces historiques non authentifiées restent des risques. Enki n'est pas un dispositif de sécurité ou d'alerte d'urgence.

Voir [ARCHITECTURE_FR.md](ARCHITECTURE_FR.md), [STARTUP_FR.md](STARTUP_FR.md) et [EXTERNAL_COMPONENTS.md](EXTERNAL_COMPONENTS.md).
