# Acceptance record

[English](ACCEPTANCE.md) | [Français](ACCEPTANCE_FR.md)

## Expression and music, December 4–5

The combined REST test succeeded; full MCP acceptance testing after anatomical correction was confirmed by the user on December 4, 2026.

Reference acceptance on December 5, 2026: 128/128 instruments rendered on a reference composition and audible fade validated; not proof of all possible compositions.

## HTTP check counts

| Record | Denied (404) | Discovery / keys (200) | MCP authentication (401) | Total |
|---|---:|---:|---:|---:|
| Security review | 15 | 3 | 2 | 20 |
| Final v1.0.0 cutover, HTTPS from the Mac | 14 | 3 | 2 | 19 |

The README and changelog cite the final cutover. The records do not identify which denied path accounts for the difference. The four mobile-browser checks were recorded separately.

## Native playback, December 5–6, 2026

### Verified native audio transport

Physical acceptance on December 5, 2026: invalid request rejected, short and long speech heard, MCP completion with integrity evidence, RAM spool empty afterward. Limits: stale spool cleanup after 600 seconds is triggered by later verified requests, not periodic; the adapter does not independently measure declared audio duration; native completion is not independent acoustic confirmation.

### Verified synchronized native expression

Physical acceptance on December 5–6, 2026: deployed adapter digest matched, invalid expressions rejected, speech, instrumental music, background mix and synchronized outro confirmed. Verified native completion and empty RAM spool. The limits of verified audio transport still apply.

## Security acceptance — December 6, 2026

The reference configuration enables all seven native flags in `gateway/.env.example`. Legacy paths remain explicitly configurable, never an automatic fallback. PyNab remains autonomous and unmodified.

**Trust boundaries.** Public access is HTTPS over TCP 443 forwarded to Caddy 8443 on the Mac; Caddy exposes only the MCP endpoint, resource metadata and required Keycloak realm routes. HTTP/1.1 and HTTP/2 only; public Server header removed. Gateway 8000, MCP 8001, Keycloak 8081, Kokoro 8880 and PostgreSQL 5432 listen on loopback. LAN audio 8765 is restricted to the rabbit's source address and expiring random tokens. SSH uses a dedicated key, strict host checking and a root-controlled forced command; the adapter account has no password login, TTY or forwarding. Its authorized key is restricted to the Mac LAN address. The Pi firewall limits TCP 22 and 8080 to that Mac, TCP 80 to the local IPv4 subnet, blocks other unsolicited inbound TCP and forwarding, and preserves loopback, established traffic, DHCP and necessary ICMP. IPv6 has no inbound TCP exception. No Pi WAN forwarding was observed in the router configuration. Source-address restrictions are not cryptographic identity.

**Audio storage.** On the Mac, a private 0700 temporary directory and a 0600 ownership lock are created per Gateway instance. Successful verified audio is removed on completion; registered tokens expire after 600 seconds. Normal shutdown removes the current directory; the in-memory token registry is not restored after restart. Every 60 seconds the Gateway checks marked orphan directories: an unlocked, same-user, correctly permissioned directory with no recent entries (mtime/ctime at least 900 seconds old) can be removed. Symlinks and unexpected objects are excluded; unmarked historical directories are not automatically deleted. Cleanup requires a running Gateway and a functioning filesystem and clock. The Pi RAM spool has separate request-triggered cleanup after 600 seconds; it is not periodic. No automatic replay of uncertain commands.

**Evidence.** Static review was targeted, not exhaustive. Local permissions, listeners and effective SSH restrictions were inspected; firewall persistence and independent Pi reboot were verified. Speech, music and synchronized expression were physically confirmed after upgrading Python and rebooting the Pi. Twenty HTTP checks passed (15 denied routes 404, three discovery/JWKS routes 200, absent and invalid MCP tokens 401); a separate mobile-network check confirmed external access and denied routes. After Caddy hardening, tested responses preserved HTTP status and authentication metadata without Server or Alt-Svc. A simulated process exit produced an orphan spool that disappeared automatically while the active spool survived. The explicit-gain and temporary-spool regression tests passed; see the distribution qualification below for the release's automated test count.

**Residual risks and limits.** SEC-01: residual files may remain while the Gateway is stopped or cleanup cannot proceed; legacy unmarked spools require manual inspection. SEC-02: LAN audio HTTP integrity is verified but confidentiality is not provided. SEC-03: the Pi runs an obsolete Raspbian 10 Buster / Linux 5.10.103+ / Python 3.7.3 stack; the firewall reduces exposure, not software vulnerabilities. SEC-04: PyNab's unauthenticated web interface remains available on the trusted LAN. SEC-05: Buster package repositories were unavailable or failed signature validation; no insecure APT bypass or OS upgrade was performed. Router UPnP remains enabled for household equipment. No complete WAN port scan, PyNab audit or native/Java dependency CVE audit was performed. The source distribution's Git history was separately checked for secrets before publication (see CHANGELOG.md). Python dependency scans returned no known vulnerabilities for covered packages; local/unindexed packages were excluded. Native completion is not independent physical confirmation; declared duration is not independently measured by the adapter. Actual DNS address change, certificate renewal and immediate revocation were not demonstrated by this audit.

## Reference Mac

Qualified Mac environment (observed, not universal minimum requirements): macOS 26.6.2, uv 0.13.10, Python 3.12.16 for both isolated environments, Caddy 2.11.9, FFmpeg 9.1, FluidSynth 2.6.3, OpenJDK 25.0.5.1, Keycloak 26.8.2, PostgreSQL 17.12.

Gateway uses `uv sync --locked --managed-python --python 3.12.16`.

Kokoro's upstream lock differs from the physically qualified package set; do not blindly sync it.

The locally recorded pre-migration package snapshot was restored using `uv pip sync` into a fresh 3.12.16 environment; 134 packages passed compatibility checks and the freeze comparison was unchanged after startup.

The current 134-distinct-distribution inventory is now versioned under requirements/ (see [EXTERNAL_COMPONENTS.md](EXTERNAL_COMPONENTS.md)), with a fresh-environment preparation recipe and read-only version checker.

A fresh checkout and virtual environment were reconstructed successfully on the reference Mac, with all 134 versions matching and uv pip check passing. spaCy 3.8.5 was reported as yanked for incorrectly specified Python 3.13 support; the reference uses Python 3.12.16.

This remains a version snapshot, not an artifact-hash lockfile or a qualified clean-machine installation.

The separate real synthesis check passed on December 6, 2026 in the reconstructed environment after downloading and verifying the model: HTTP 200, non-silent MP3 (58,028 bytes, 3.62 seconds at 24 kHz), with backend logs showing MPS.

See [EXTERNAL_COMPONENTS.md](EXTERNAL_COMPONENTS.md) for evidence and limitations.

This isolated synthesis check alone does not qualify actual supervisor startup or physical playback; the subsequent cutover acceptance is documented below.

The local reference model/configuration and voice digests match the pinned upstream values; the accompanying SoundFont license was inspected.

Gateway dependency check covered 33 packages.

Python vulnerability scans covered installed indexed packages, not local/unindexed packages (Enki Gateway, Kokoro-FastAPI and en-core-web-sm).

No comprehensive OS/native/Java CVE assessment.

## Verified audio acceptance

```bash
(cd gateway && uv run --locked python -m unittest discover -s tests)
(cd native && python3 -m unittest discover -s tests)
bash status.sh
```

Expected: 178 Gateway/MCP and 71 native adapter tests. Through the restricted SSH identity, submit an invalid verified_audio request (invalid token/digest): expect rejected/invalid_request; state must remain queryable. When awake and idle, test short and long speech through MCP; expect completed with “Audio integrity verified on Enki and native processing completed; not independent physical confirmation.” Confirm audible playback manually. As administrator check `sudo ls -la /dev/shm/enki-audio` after completion; expect no residual audio. Never automatically retry unknown. Combined choreography is not covered by this acceptance. These checks passed on December 5, 2026.

## Verified expression acceptance

Deploy the adapter supporting verified_expression using the verified audio deployment procedure above, then verify its SHA-256 and run the native tests (71 expected). With the Gateway stopped, verify that a structured expression with an insufficient declared audio duration or a raw animation opcode is rejected, and that state remains queryable. Enable ENKI_NATIVE_VERIFIED_EXPRESSION=on in gateway/.env along with ENKI_NATIVE_VERIFIED_AUDIO=on and ENKI_NATIVE_ANIMATION=on and their existing native prerequisites. Restart normally. Run the Gateway suite (170 expected, including the explicit-gain regression test).

Through MCP test spoken expression with LEDs/ears, instrumental music with musical_animation, background music with speech, and outro with music-relative animation. Require explicit verified completion and confirm audible/visible behavior separately. Music volume is the requested amplitude gain in every placement (0.05–1), with no extra background reduction. Refresh MCP tool discovery after updating the server description. Check the RAM spool is empty after completion. The physical checks passed December 5–6, 2026. The extra gain regression test and refreshed tool discovery were subsequently confirmed. No PyNab change or new service is required.

## Generic distribution qualification

December 6, 2026 cutover acceptance: the independent source tree started with `bash start.sh --public` on the reference infrastructure (six running services; no DNS Updater). `/v1/health` returned `status: ok` for gateway, enki, speech and music. All 134 Kokoro versions still matched after startup. The existing remote MCP connection returned idle, available and commands enabled, with no physical command submitted. Subsequent remote MCP physical acceptance passed: speech alone, original instrumental music and speech followed by a synchronized original musical outro. All three returned completed with explicit audio integrity verification; the user confirmed complete playback, music placement, LED changes, ear movements and return to the initial state. An initial invalid music request returned HTTP 422 before the corrected composition succeeded. No automatic retry of an uncertain physical outcome was involved. After physical acceptance, `/dev/shm/enki-audio` was empty, mode 0700, owner and group enki-adapter. All 19 HTTPS checks with TLS verification enabled passed from the home-network Mac: 14 forbidden paths returned 404 (root, administration, master realm, documentation, REST endpoints and metrics), three public metadata endpoints returned 200 (MCP resource, OIDC discovery and JWKS), and two MCP tools/list requests returned 401 (missing and invalid token). A separate mobile-network check was then confirmed by the user: Wi-Fi disabled, public MCP resource metadata and OIDC discovery accessible, /admin/ and /docs returning Not found. This targeted browser check is not an exhaustive external exposure assessment.

All three Caddyfiles were adapted successfully on December 6, 2026 with synthetic settings. Two formatting warnings, no syntax error. To also check the public HTTPS configuration's adapted JSON structure, run from the root:

```bash
python3 scripts/check_caddy_config.py
```

This check passed on December 6, 2026 with Caddy on the reference Mac: expected hostname/listener, HTTP/1.1 and HTTP/2, two MCP routes, seven identity path patterns, loopback upstreams, forwarded headers, disabled admin API, Server header removal and default 404. This static check does not start Caddy or exercise actual requests, authentication or TLS. It is separate from the 254 automated tests and requires Caddy to be installed.


All three suites were run separately on macOS on December 6, 2026: 254 tests passed. Use `bash test.sh` to reproduce them without hardware. The isolated runner subsequently passed all 254 tests on macOS; the first Ubuntu GitHub Actions workflow (commit ee1b65a) also succeeded. The static Caddy check, public HTTPS startup without DNS Updater, existing remote MCP access and physical acceptance on the reference infrastructure also passed. Standalone local/OAuth-only startup, comprehensive external exposure assessment and live optional DNS operations are distinct checks; no DNS write is required for qualification. Automated tests require no real DNS changes.
