# Enki

[English](README.md) | [Français](README_FR.md)

**A Nabaztag as a communication channel between ChatGPT and the household.**

Enki is a personal project that gives a Nabaztag fitted with a TagTagTag board a new lease of life. It delivers spoken messages and physical expressions to the household from a local interface or an assistant compatible with MCP (Model Context Protocol), including ChatGPT.

The aim is not to turn the rabbit into an autonomous conversational assistant. The model understands the intent and composes the message; Enki speaks it and can accompany it with LED and ear choreography. Speech synthesis runs locally on a Mac, without a cloud text-to-speech service.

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

Start with the architecture to understand the system, then consult the operations guide to install or start it. See [external component provenance](EXTERNAL_COMPONENTS.md), [changelog](CHANGELOG.md), [contribution guide](CONTRIBUTING.md) and [security policy](SECURITY.md).

## Project status — v0.9.0 Reliability distribution

Independent distribution: 254 automated tests passed on December 6, 2026 (170 Gateway/MCP, 71 Native Adapter, 13 configuration/DNS). The independent distribution also passed public-mode startup on the reference infrastructure, without the optional DNS Updater, and remote MCP speech, original music and synchronized musical expression with verified native completion and user-confirmed physical playback. The historical acceptance results below refer to the original reference installation. The post-playback RAM spool was empty, all 19 HTTPS checks from the home-network Mac passed, and the user confirmed four additional checks on a mobile network. These targeted results are not a clean-machine qualification or a comprehensive external exposure audit.

- Local French speech synthesis with Kokoro, FFmpeg and FFprobe; maximum 2,000 characters and 240 seconds of audio.
- Six physical REST/MCP capabilities: speech, LEDs, ears, silent animation, synchronized expression and original music; a seventh MCP tool reads state without physical action.
- Reference Native Adapter over restricted SSH, SHA-256 verification before playback, local choreography and autonomous PyNab.
- Playback and choreography physically validated; native acceptance on December 5–6, 2026. Final result: 170 Gateway/MCP and 71 native tests.
- Authenticated REST Gateway and restricted audio distribution.
- Local and remote MCP, Keycloak OAuth, MFA and PostgreSQL.
- Caddy reverse proxy, public Let's Encrypt certificate, optional Gandi DNS monitoring and service supervision.
- MCP discovery and invocation from ChatGPT validated; message reformulation and remote physical playback confirmed by the user on December 1, 2026.

Command status does not guarantee that anyone heard the message. The project implements neither household listening nor microphone access. The reference native transport does not require NabBlockly; do not expose the historical interfaces directly to the Internet.

## Hardware-independent tests

From the repository root, with uv and Python 3.12:

```bash
bash test.sh
```

All three suites use a temporary copy of Python files only and a synthetic key, without loading personal configuration or starting services. A few HTTP tests use an ephemeral loopback port. The lockfile is checked first.

## Musicality (v0.7.0)

Local synthesis of original MIDI compositions, speech/music mixing and musical choreography. Local rendering and REST playback confirmed by the user on December 4, 2026; final MCP acceptance testing, musical synchronization and regression tests confirmed on December 5, 2026.

Secrets, LAN addresses and deployment settings belong in unversioned local configuration. The public DNS hostname and corresponding OAuth settings are configurable; the Gandi DNS Updater is optional. Security mechanisms and their limitations are described in the architecture documentation.

---

## Historical acceptance

The milestone test counts below are historical; the final v0.9.0 result is 241 tests. A personal project, independent of professional use.

## Presence (v0.8.0)

State queries through REST and MCP (seven tools in total), supervision and local diagnostics. Physical commands are rejected unless Enki is idle and both state sources agree. Since v0.9.0 the native adapter is primary, corroborated by NabWeb; NabBlockly was the historical primary source. No remote wake-up API; application SSH is restricted to the adapter. The native sleep schedule remains autonomous. Process readiness is distinct from dependency health. The user confirmed 92 unit tests and silent rendering of all 128 General MIDI programs on December 5, 2026.

## Family Access (v0.8.1)

Keycloak offline OAuth sessions are configured with a 90-day inactivity limit, a maximum lifetime of 365 days, five-minute access tokens and refresh token rotation. Persistence of the existing connection after restarting was confirmed by the user. The maximum session lifetime does not guarantee seamless reconnection on the client side.

Explicit allowlist of authorized UUIDs through `ENKI_ALLOWED_SUBS` (or the legacy `ENKI_ALLOWED_SUB`, never both). The `enki:speak` role remains mandatory. Validation is shared by the supervisor and MCP server. All 94 unit tests passed and public-mode startup with the allowlist was validated. End-to-end OAuth testing with a second identity and its revocation were not demonstrated: the free family ChatGPT account could not install the custom MCP server through the tested workflow. The plugin has not been shared or published.

## Reliability (v0.9.0)

Milestone 9.6 — Verified Audio Delivery was accepted on December 5, 2026: 153 Gateway/MCP tests and 64 native adapter tests passed (217 total). Short speech and the complete poem *Le Dormeur du val* were heard by the user after MCP returned `completed` with explicit integrity verification. The RAM spool was empty afterward.

With verified native audio enabled, the rabbit downloads and verifies the entire audio file before local playback. No automatic streaming fallback or retry on uncertain outcomes. At milestone 9.6, audio with choreography still used the historical transport. See the architecture and operations guides for configuration and limitations.

### Milestone 9.7 — Verified Audio & Choreography

Physical acceptance on December 5–6, 2026: speech with LEDs and ears, original music with choreography, speech with background music after gain correction, and speech followed by a music-relative synchronized outro. All returned verified native completion and the user confirmed physical playback. The RAM spool was empty afterward. 71 adapter and 159 Gateway/MCP tests passed, including the Gateway suite after the gain correction. The explicit-gain regression test subsequently passed.

The reference configuration enables all seven native flags in `gateway/.env.example`, including `ENKI_NATIVE_VERIFIED_EXPRESSION=on`; install the adapter first and follow the operations guide. The final mixed and padded MP3 is verified before playback. The music volume is now an explicit amplitude multiplier for every placement; there is no hidden background attenuation. No independent acoustic measurement or guarantee of equal perceived loudness.

### Security acceptance — December 6, 2026

Full native reference configuration, restricted SSH, verified audio, persistent Pi firewall, filtered HTTPS exposure and orphan audio spool cleanup validated on the reference installation. 169 Gateway/MCP and 71 native adapter tests passed (240 cumulative). Limitations remain: obsolete Pi OS, unencrypted LAN audio, unauthenticated PyNab LAN UI and no independent acoustic confirmation. See ARCHITECTURE.md and STARTUP.md. Targeted, non-exhaustive audit.

## Final v0.9.0 acceptance

December 6, 2026: targeted resilience and operations review, HTTP 200 health check, dependency health check fix and associated regression test. 170 Gateway/MCP tests and 71 Native Adapter tests passed (241 total). Prior physical acceptance remains applicable. Not every failure scenario was reproduced on hardware.

## License

Copyright 2026 Christophe Bandini. Project code is licensed under [Apache-2.0](LICENSE); see [NOTICE](NOTICE). External components, speech models and SoundFonts retain their own licenses. No speech models or SoundFonts are distributed in this repository. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for external components and their licenses.
