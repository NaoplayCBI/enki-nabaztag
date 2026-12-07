# Changelog

[English](CHANGELOG.md) | [Français](CHANGELOG_FR.md)

## v1.0.1 — Maintenance

- Remove generated Python package scaffolding and the placeholder console entry point; the documented service supervisor remains the launcher.
- Describe the Gateway distribution and clarify why signing keys are fetched from the trusted local Keycloak independently of the public OAuth issuer.
- Resolve unused imports, loop-variable and closure lint findings; make the intentionally unequal adjacent-interval zip explicit.
- Add pinned Ruff checks (F and B rules) in CI, targeting Python 3.12 for Gateway/scripts and Python 3.7 for the standalone native adapter.
- Add eight tests comparing the independent MTL encoders byte for byte, including valid LED, ear and animation outputs, durations and common rejected inputs. The automated suite contains 262 tests.

The REST/MCP contracts, runtime dependency versions, native adapter and deployment configuration are unchanged. Physical acceptance evidence below is from the v1.0.0 implementation; this maintenance update is validated separately by the automated suites.

## v1.0.0 — Initial public release

First public source release, with configurable deployment settings, based on the implementation qualified on the reference infrastructure on December 6, 2026. The release version update changes version identifiers, not runtime behavior. The physical and integration evidence below was collected before that update.

### Capabilities

- Local French speech synthesis, original MIDI music, LED and ear control, silent animation, synchronized speech/music/choreography, and read-only state queries.
- Authenticated local REST Gateway and seven MCP tools; optional OAuth-protected remote MCP.
- Restricted SSH Native Adapter, verified SHA-256 audio delivery, synchronized native expressions, private transient audio storage and explicit playback outcomes.
- Autonomous PyNab sleep behavior; no household listening, remote wake-up, silent legacy fallback or automatic retry of unknown outcomes.

### Source distribution

- Apache-2.0 license and third-party notices.
- Configurable public hostname and OAuth settings, optional Gandi DNS updater, local-only startup by default.
- Bilingual architecture and operations documentation; external component provenance and reference package inventory.
- Isolated test runner and read-only-permission GitHub Actions workflow.

### Acceptance evidence

- 254 automated tests passed on macOS and Ubuntu: 170 Gateway/MCP, 71 Native Adapter and 13 configuration/DNS tests.
- Public-mode cutover on the reference infrastructure: six services, no DNS Updater, healthy dependencies, remote MCP access and verified native speech, original music and synchronized expression with user-confirmed physical playback.
- Post-playback RAM spool empty with expected owner and mode 0700. All 19 HTTPS checks from the home-network Mac passed (14 forbidden paths returned 404, three public metadata endpoints returned 200, two unauthorized MCP requests returned 401; TLS certificate verification enabled). Four additional browser checks on an external mobile network were user-confirmed: MCP resource metadata and OIDC discovery accessible, /admin/ and /docs denied. This does not constitute a full external network exposure assessment.
- Kokoro source and Python environment reconstructed on the reference Apple Silicon Mac, 134 distribution versions matched; pinned model/voice integrity verified and real French MP3 synthesis succeeded.

Pre-publication confidentiality review (snapshot `a3981ee`, December 6, 2026): Gitleaks scanned 19 commits and reported no leaks. A separate local exact-value search covered all 19 reachable commits and 134 distinct blobs against 19 known private values, with zero matches. The history has one root and no merge commits; all 19 author and 19 committer email fields use GitHub noreply addresses. These targeted checks are not a guarantee of absence of every secret or personal datum.

See [EXTERNAL_COMPONENTS.md](EXTERNAL_COMPONENTS.md) and the [operations guide](STARTUP.md) for precise evidence and limitations. Reference deployment acceptance is not evidence of qualification on a clean machine or of comprehensive external HTTPS exposure verification. The obsolete historical Pi OS, unencrypted LAN audio and legacy unauthenticated web interfaces remain documented risks. No guaranteed acoustic confirmation.
