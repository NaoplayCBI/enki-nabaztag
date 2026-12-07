# Enki

[English](README.md) | [Français](README_FR.md)

**A Nabaztag as a communication channel between ChatGPT and the household.**

Enki is a personal project that gives a Nabaztag fitted with a TagTagTag board a new lease of life. It delivers spoken messages and physical expressions to the household from a local interface or an assistant compatible with MCP (Model Context Protocol), including ChatGPT.

The aim is not to turn the rabbit into an autonomous conversational assistant. The model understands the intent and composes the message; Enki speaks it and can accompany it with LED and ear choreography. Speech synthesis runs locally on a Mac, without a cloud text-to-speech service.

<table>
  <tr>
    <td align="center" valign="middle">
      <img src="assets/enki.jpg" alt="Enki, a Nabaztag with illuminated LEDs and striped ears" width="160">
    </td>
    <td align="center" valign="middle">
      <a href="https://youtu.be/A8aGcIRuZrc"><img src="https://i.ytimg.com/vi/A8aGcIRuZrc/hqdefault.jpg" alt="Watch Enki in action on YouTube" width="400"></a><br>
      <a href="https://youtu.be/A8aGcIRuZrc">▶ Watch Enki in action on YouTube</a>
    </td>
  </tr>
</table>

## Example

> Tell everyone at home through Enki that I'll be back soon.

The MCP client can compose a natural message addressed to the household, identifying the sender when known. It submits the text to be spoken and, if requested, an expressive timeline. Verbatim playback can also be requested.

## Architecture

```mermaid
flowchart LR
    C[ChatGPT / MCP client] -->|HTTPS| R[Caddy]
    R -->|OAuth| I[Keycloak]
    I --> D[(PostgreSQL)]
    R --> M[MCP Server]
    M --> G[Enki Gateway]
    G --> K[Kokoro / FluidSynth / FFmpeg]
    G -->|Restricted SSH| A[Native Adapter]
    A -->|Local Nabd| N[Nabaztag / PyNab]
    A -->|Verified audio download| G
    G -->|Independent state| W[NabWeb]
```

The Gateway exposes domain capabilities independently of the speech engine and Nabaztag hardware interfaces. The MCP server makes these capabilities available to agents. Remote access relies on HTTPS, OAuth, an authorized identity and a reverse proxy with an explicit route allowlist.

## Documentation

| Document | English | Français |
|---|---|---|
| Software architecture, components, interfaces, call flows, security and limitations | [ARCHITECTURE.md](ARCHITECTURE.md) | [ARCHITECTURE_FR.md](ARCHITECTURE_FR.md) |
| Prerequisites, local configuration, startup, shutdown, tests and public-mode operations | [STARTUP.md](STARTUP.md) | [STARTUP_FR.md](STARTUP_FR.md) |
| Acceptance records and validation limits | [ACCEPTANCE.md](ACCEPTANCE.md) | [ACCEPTANCE_FR.md](ACCEPTANCE_FR.md) |
| Gateway and MCP adapter | [gateway/README.md](gateway/README.md) | [gateway/README_FR.md](gateway/README_FR.md) |
| External component provenance | [EXTERNAL_COMPONENTS.md](EXTERNAL_COMPONENTS.md) | [EXTERNAL_COMPONENTS_FR.md](EXTERNAL_COMPONENTS_FR.md) |
| Third-party licenses and attribution | [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | [THIRD_PARTY_NOTICES_FR.md](THIRD_PARTY_NOTICES_FR.md) |
| Changelog | [CHANGELOG.md](CHANGELOG.md) | [CHANGELOG_FR.md](CHANGELOG_FR.md) |
| Contribution guide | [CONTRIBUTING.md](CONTRIBUTING.md) | [CONTRIBUTING_FR.md](CONTRIBUTING_FR.md) |
| Security policy | [SECURITY.md](SECURITY.md) | [SECURITY_FR.md](SECURITY_FR.md) |

Start with the architecture to understand the system, then consult the operations guide to install or start it.

## Capabilities — v1.0.1

- Speech: local French speech synthesis with Kokoro, FFmpeg and FFprobe.
- Music: local rendering of original MIDI compositions with FluidSynth, 128 General MIDI programs, and musical accompaniment before, during or after speech.
- Physical expression: LEDs, ears, silent animation, and choreography synchronized with speech or music.
- Read-only state queries: availability, sleep state and whether commands are enabled.

These capabilities are exposed through an authenticated REST API and seven MCP tools. Physical commands require an awake, idle Nabaztag; PyNab retains control of its sleep schedule.

## Installation and operations

[Local quick start: clone Enki and play your first “Bonjour”](STARTUP.md#local).

The reference configuration uses an Apple Silicon Mac for local services and a Raspberry Pi with a TagTagTag board and PyNab for the Nabaztag. External components are installed separately. Consult the [operations guide](STARTUP.md) and [component inventory](EXTERNAL_COMPONENTS.md) for prerequisites, qualified versions, local configuration and native adapter installation.

Local mode is the default. Remote MCP access is optional, using Caddy, HTTPS, Keycloak OAuth and PostgreSQL. Gandi DNS monitoring is also optional.

Once the installation is configured, run from the repository root:

```bash
bash start.sh
```

From another terminal, `bash status.sh` reports service status and `bash stop.sh` stops the services. For remote access, follow the dedicated configuration procedure before enabling `--public` mode.

## Security and limitations

- Native transport over restricted SSH, private audio download and SHA-256 verification before playback.
- REST authentication; remote mode adds OAuth, an explicit identity allowlist, required role and HTTPS route filtering.
- No microphone access, household listening, remote wake-up or automatic fallback to the legacy transport.
- Native completion does not prove that a message was heard; uncertain outcomes must never be retried automatically.

Do not expose internal services or Raspberry Pi interfaces directly to the Internet. The historical Pi operating system is obsolete, LAN audio is unencrypted and some legacy interfaces are unauthenticated. Consult the [security policy](SECURITY.md) and the [detailed limitations](ARCHITECTURE.md).

## Qualification

Version v1.0.1 preserves the public capabilities of v1.0.0 and adds eight tests comparing the two independent MTL encoders byte for byte. The automated suite now contains 262 tests (178 Gateway/MCP, 71 Native Adapter, 13 configuration/DNS), with Ruff checks in CI.

The implementation underlying v1.0.0 was qualified on December 6, 2026 on the reference infrastructure:

- 254 automated tests passed on macOS and Ubuntu (170 Gateway/MCP, 71 Native Adapter, 13 configuration/DNS).
- Reconstructed Kokoro environment, all 134 distribution versions matched, real speech synthesis validated.
- Public-mode startup without DNS monitoring, MCP access from ChatGPT and confirmed physical playback of speech, music and synchronized expression.
- Empty post-playback RAM spool, 19 HTTPS checks passed from the Mac and four additional checks on a mobile network.

[Acceptance record](ACCEPTANCE.md).

To reproduce the hardware-independent tests, with uv and Python 3.12, run from the repository root:

```bash
bash test.sh
```

All three suites use a temporary copy of Python files and a synthetic key, without loading personal configuration or starting Enki services. A few HTTP tests use an ephemeral loopback port. The lockfile is checked first.

## License

Copyright 2026 Christophe Bandini. Project code is licensed under [Apache-2.0](LICENSE); see [NOTICE](NOTICE). External components, speech models and SoundFonts retain their own licenses. No speech models or SoundFonts are distributed in this repository. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for external components and their licenses.

## Acknowledgements

Enki was designed and developed by Christophe Bandini with the assistance of OpenAI Codex.
