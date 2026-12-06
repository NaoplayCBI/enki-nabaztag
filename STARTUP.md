# Enki — Operations — v0.9.0

[English](STARTUP.md) | [Français](STARTUP_FR.md)

v0.9.0 reference as of December 6, 2026: full native configuration qualified, seven supervised processes with DNS, 241 passing tests and confirmed physical acceptance on the reference installation. The generic distribution passed 254 automated tests (including 13 new deployment tests); its public-mode startup and remote MCP physical acceptance passed on the reference infrastructure. This guide assumes working PyNab and installed external components; it is not a turnkey clean-machine installer. Earlier milestone acceptance is retained as history.

## Prerequisites

Mac on the home network, Enki powered on for physical commands, reserved LAN IPv4 addresses, uv and Python 3.12 (qualified 3.12.16), FFmpeg and FFprobe, FluidSynth and General MIDI SoundFont for music, Kokoro-FastAPI and its preinstalled models. On the Pi: existing PyNab (reference v1.0.2, see EXTERNAL_COMPONENTS.md), local Nabd on 10543, NabWeb on 80, restricted SSH and native adapter (qualified Python 3.7.3). For OAuth: Keycloak, Java and PostgreSQL 17 installed, enki realm, authorized user, enki:speak role. In public mode: configured confidential OAuth client (e.g. enki-chatgpt), PKCE S256, MFA, public issuer and audience, Caddy, DNS A record and TCP NAT from 443 to 8443. PostgreSQL secret stored in Keychain (service Enki-Keycloak-PostgreSQL, account keycloak). ENKI_CADDY_BIND is the Mac's reserved LAN address. See [ARCHITECTURE.md](ARCHITECTURE.md).

Local configuration in gateway/.env (see .env.example), REST key in gateway/.api-key. Never commit them. ENKI_ALLOWED_SUBS contains comma-separated authorized UUIDs; ENKI_ALLOWED_SUB remains supported for a single identity. Never configure both simultaneously. ENKI_HOME_GATEWAY_MAC contains the home router MAC address. For the optional DNS Updater, the Gandi token is stored in macOS Keychain (service Enki-Gandi-LiveDNS, account enki). Do not include secrets in arguments or logs that will be shared.

Reference external component revisions and digests are recorded in [EXTERNAL_COMPONENTS.md](EXTERNAL_COMPONENTS.md). Consult it before preparing Kokoro or the SoundFont; Kokoro's upstream lockfile is not a qualified reproduction of the reference environment.

## Prepare local configuration

Copy `gateway/.env.example` to `gateway/.env` only if it does not exist. Replace ENKI_URL and AUDIO_URL with reserved private IPv4 HTTP origins for the Pi (8080) and Mac (8765); NabWeb is queried on 80 using the host of ENKI_URL. All seven native flags are on in the template, off in code by default when absent. Install the Native Adapter before startup (see its dedicated section). Create a random REST key in gateway/.api-key with mode 0600, without overwriting an existing key; protect .env with 0600 too. From gateway run `uv sync --locked --managed-python --python 3.12.16` for the qualified environment. Keep Kokoro-FastAPI and its environment separate; the external startup script must be present. Install the SoundFont described below for music. Public mode requires an explicit deployment hostname and OAuth client; Gandi is not required (see Public-mode operations).

## Startup

The launch scripts use uv in the Gateway environment; they do not themselves guarantee locked dependencies. Prepare the environment with uv sync --locked, then check git status after startup. For verified audio, the origin configured in /opt/enki-adapter/audio-origin must match AUDIO_URL exactly.

From the repository root:

| Command | Services |
|---|---|
| `bash start.sh` | Kokoro and Gateway |
| `bash start.sh --oauth` | + PostgreSQL, production Keycloak and MCP HTTP |
| `bash start.sh --oauth --dns` | + DNS Updater, read-only |
| `bash start.sh --oauth --dns-apply` | + DNS Updater, conditional writes |
| `bash start.sh --public` | Six services: OAuth + Caddy HTTPS, no DNS Updater |
| `bash start.sh --public --dns` | Seven services, read-only Gandi DNS |
| `bash start.sh --public --dns-apply` | Seven services, conditional Gandi DNS writes |

DNS options are mutually exclusive. Startup remains deliberate. The supervisor waits for HTTP responses from Kokoro, Gateway and, if requested, Keycloak and MCP; the DNS Updater is a monitoring process without a blocking readiness check. It rejects a second supervisor. The ready state guarantees neither physical playback nor DNS success, HTTPS availability or certificate availability.

The supervisor isolates the Kokoro Python environment from the Gateway environment and sets API_LOG_LEVEL=WARNING, HF_HUB_OFFLINE=1 and HF_HUB_DISABLE_TELEMETRY=1 for Kokoro. Models must already be present. Updating models must be deliberate, with integrity and provenance checks; do not change expected hashes just to suppress a warning. Hub offline mode does not prohibit all outbound traffic.

## Status and shutdown

In another terminal:

```bash
cd ~/enki-nabaztag
bash status.sh
bash stop.sh
```

Status indicates processes, not their continuous health. Ctrl+C in the supervisor terminal also stops the services. The supervisor sends SIGTERM and then SIGKILL to remaining process groups after the shutdown timeout. PostgreSQL is shut down cleanly after its dependants (SIGINT). Inspector is independent.

Check after shutdown:

```bash
lsof -nP -iTCP:8000 -iTCP:8001 -iTCP:8081 -iTCP:8880 -iTCP:8765 -iTCP:5432 -iTCP:8443 -sTCP:LISTEN
```

No Enki listener should remain. Identify any remaining process before stopping it.

## Tests and code updates

From the repository root, without stopping Enki or creating local configuration:

```bash
bash test.sh
# Optional: bash test.sh -v
```

The script checks the lockfile, uses the Gateway uv environment and copies only Python files to a private temporary directory. It supplies a synthetic REST key and documentation-only addresses, without loading .env, the actual key or inherited Enki environment variables. Native flags are disabled in this test environment; dedicated tests simulate them. No production service is started; isolated HTTP tests use ephemeral loopback ports. The temporary copy is removed on normal exit, including when tests fail.

The December 6, 2026 automated acceptance comprises 170 Gateway/MCP, 71 native and 13 configuration/DNS tests, 254 passed in total. All tests must pass before a tag. Updating the running installation remains a separate operation: stop the affected services before changing their code or configuration, check the repository, fetch the changes and prepare dependencies with uv sync --locked. Inspect any lockfile diff before committing.

## MCP testing

To reproduce the historical local test, use separate local OAuth settings (appropriate issuer, audience, client and frontend URL). Do not modify the live public configuration. In local HTTP mode, start with --oauth. Start Inspector separately:

```bash
npx -y @modelcontextprotocol/inspector@latest
```

Streamable HTTP transport, URL http://127.0.0.1:8001/mcp, OAuth client enki-inspector (public, no secret), scope openid, local redirect http://127.0.0.1:6274/oauth/callback. Use the dedicated user, not the Keycloak administrator. Clear Inspector's OAuth state and reauthenticate if needed. Never share tokens.

Verify discovery of all seven tools: enki_get_state (read-only), enki_speak (short sentence, then over 1,000 characters up to 2,000), enki_set_leds, enki_move_ears, enki_animate, enki_play_music (original composition with optional choreography), enki_express (speech with music and/or animation). Invoke physical commands only on request, with Enki awake and idle, respecting the lock and rate limit. Left/right refer to Enki's own anatomy. Check the end of animations and the return to idle. Test authentication failures using local test procedures. Verify actual speech.

In stdio mode, start only the required services; the MCP client launches its own process: `uv --directory /path/to/enki-nabaztag/gateway run --locked python mcp_server.py`. This local mode does not use OAuth.

## REST testing

Swagger: http://127.0.0.1:8000/docs (Authorize with the local key). Do not publish screenshots containing the key.

- completed: correlated native completion; for verified audio the detail also attests integrity verification. No independent physical confirmation.
- submitted: positive legacy NabBlockly response, not physical confirmation.
- rejected, failed, canceled, expired: native execution outcomes; no cancellation tool exposed.
- unknown: the command may have executed; do not retry automatically.
- HTTP 502 with failed detail: identified failure before possible submission.
- HTTP 409: known non-idle state; HTTP 429: concurrency or rate limiting; HTTP 503: disabled or unknown/unreachable state.

The six physical POST endpoints are /v1/speech, /v1/leds, /v1/ears, /v1/animate, /v1/music and /v1/express. GET /v1/state and /v1/diagnostics require authentication; /v1/live and /v1/health are local and do not require a key. Health may return HTTP 200 with status degraded. Also test validation 422, lock 429 and disabling 503. Other HTTP errors (particularly authentication and validation) retain their meaning. MCP converts non-200 REST responses into generic errors; some transport and decoding errors become unknown (sometimes without message_id). Not every malformed response shape is covered.

## DNS Updater (Gandi, optional)

Set ENKI_DNS_ZONE and ENKI_DNS_RECORD (zone and relative non-apex name) in gateway/.env. They must identify an existing single-value A record; if ENKI_PUBLIC_HOST is set, the hostnames must match. ENKI_HOME_GATEWAY_MAC and the Keychain token are required. Launch this service only if Gandi is your DNS provider.

Standalone mode must not run alongside the supervised watcher. From gateway/:

```bash
uv run --locked python ../scripts/dns_updater.py
```

Read-only. To verify rejection of an unknown router, even in write mode:

```bash
ENKI_HOME_GATEWAY_MAC=00:00:00:00:00:00 uv run --locked python ../scripts/dns_updater.py --apply
```

Expected: DNS skipped. On the recognized network, --apply permits a write only if the public IPv4 address differs. --watch repeats every 300 seconds. The script preserves the TTL and checks Gandi's response after writing. Actual writing following a real IP change has not yet been validated. Do not artificially trigger a DNS change. MAC addresses and routes do not provide cryptographic authentication and cannot detect every VPN. Process status alone is insufficient: read DNS messages.

## Local disable switch

```bash
touch ~/enki-nabaztag/gateway/.speech-disabled
```

Blocks new commands and new audio downloads. Does not guarantee interruption of playback already underway. Deliberate reactivation: `rm ~/enki-nabaztag/gateway/.speech-disabled`.

Private audio files, Enki source IP and random token valid for 600 seconds, automatic cleanup during normal operation. One command at a time; five-second interval after a definite native outcome. Uncertain outcomes add a conservative reservation (see architecture timeouts). Legacy mode reserves at least nominal duration. Abrupt shutdown may leave temporary files; marked orphan directories are cleaned by the running Gateway as described below.

## Troubleshooting

- Kokoro: check models are present and port 8880; exceptions may contain sensitive data, so review logs before sharing.
- Gateway: port 8000, local configuration and integrated audio server on 8765. Do not run a legacy audio server in parallel.
- OAuth: port 8081, MCP 8001, issuer, audience, client, subject and role; previously issued tokens may remain valid until expiry.
- Speech/music: check /v1/health, idle state, audio address and Pi root-owned origin, SSH key/known_hosts, RAM spool, FFprobe, FluidSynth and SoundFont. Verified audio SSH invocation timeout is audio duration +70 s, excluding lock wait; legacy NabBlockly read timeout is nominal duration +30 s. Never retry unknown automatically.
- DNS: check home network, local MAC, routes and Keychain without disclosing credentials.

## Public-mode operations

**Hostname configuration.** Set the following values in gateway/.env, replacing the example hostname with a DNS name you control and its public A record. Configure the Keycloak enki realm (public frontend URL), confidential client, audience, allowed redirects and MFA consistently. The supervisor checks URL consistency and passes the hostname to Caddy. The --public mode alone does not use Gandi or ipify.

```dotenv
ENKI_PUBLIC_HOST=enki.example.net
ENKI_OAUTH_ISSUER=https://enki.example.net/realms/enki
ENKI_MCP_RESOURCE=https://enki.example.net/mcp
ENKI_OAUTH_AUDIENCE=https://enki.example.net/mcp
ENKI_OAUTH_CLIENT=enki-chatgpt
# Fill in actual values locally:
ENKI_CADDY_BIND=
ENKI_HOME_GATEWAY_MAC=
# Only for --dns / --dns-apply:
# ENKI_DNS_ZONE=example.net
# ENKI_DNS_RECORD=enki
```

The public hostname must be an ASCII DNS name with no port, path or wildcard; OAuth URLs must match exactly. Caddy binds only to the reserved LAN IPv4 of the Mac; HTTP/1.1 and HTTP/2, no HTTP/3, and Server header removal. Check the public OIDC discovery metadata before connecting clients. Do not expose administrative interfaces. Without the DNS Updater, home-network verification relies on the physical route, gateway MAC and reserved local address; Gandi/ipify route checks are reserved for DNS operations.

The home router forwards only TCP 443 to port 8443 on the reserved Mac. Caddy uses TLS-ALPN-01 and renews the certificate automatically when the service and network are available. Do not open port 80 or internal ports. The supervisor checks the home network before and during public mode; this check is not a cryptographic guarantee. In an incident, disable the NAT rule and stop the supervisor. Do not let another service listen on port 8443 while the NAT rule is active.

ChatGPT: public HTTPS MCP server, preregistered OAuth client enki-chatgpt, client_secret_post, exact callback https://chatgpt.com/connector_platform_oauth_redirect, originally scope openid only, additional OIDC disabled. See the Family Access section below for the subsequent offline_access configuration. Do not publish or share the plugin. Refresh tools after MCP changes. The client composes messages and submits text, original music and/or a LED/ear timeline depending on the tool; no arbitrary external files. No microphone access is added. From an external network, check MCP/OIDC metadata (200), anonymous MCP access (401), administrative and internal API routes (404). Test verbatim playback, reformulation, recipient handling and absence of unsolicited invocation. Never automatically retry an unknown result.

The external tests performed do not constitute an exhaustive audit. Actual certificate renewal and a DNS write following an IP change remain to be tested.

See [ARCHITECTURE.md](ARCHITECTURE.md).

## Musicality prerequisites and acceptance tests (v0.7.0)

Historical acceptance retained; use v0.9.0 test targets and configuration for a current installation.

Install FluidSynth with brew install fluid-synth. Place FluidR3_GM.sf2 and its license in music/soundfonts/ at the repository root (outside Git). Check fluidsynth --version. FFmpeg and FFprobe remain required. No new service needs to be started. From gateway, run uv run --locked python -m unittest discover -s tests -v. Restart in the usual mode (bash stop.sh followed by bash start.sh --public, or --public --dns / --public --dns-apply if desired). In local Swagger, test /v1/music and then /v1/express with music (intro/background/outro) and musical_animation. Check 401 without a key, 422 for an invalid composition, ear limits and absence of speech regressions. Refresh the Enki plugin tools in ChatGPT and check discovery of seven tools in v0.9.0 (six at the Musicality milestone), then test an original composition and a remote musical expression. Do not automatically retry commands with unknown status.

## Presence acceptance tests (v0.8.0)

Historical acceptance retained; use v0.9.0 test targets and configuration for a current installation.

The supervisor uses /v1/live for Gateway startup; /v1/health checks dependencies without blocking startup when the rabbit is unavailable. Query the four endpoints separately from the Mac:

```bash
curl -sS --max-time 15 http://127.0.0.1:8000/v1/live
curl -sS --max-time 30 http://127.0.0.1:8000/v1/health
curl -sS --max-time 30 http://127.0.0.1:8000/v1/state -H "Authorization: Bearer $(cat gateway/.api-key)"
curl -sS --max-time 15 http://127.0.0.1:8000/v1/diagnostics -H "Authorization: Bearer $(cat gateway/.api-key)"
```

Refresh the plugin if needed to discover seven tools including enki_get_state. Test idle and asleep: physical commands are rejected outside idle (409) or when state is unknown (503). State queries remain available. Do not retry automatically.

### Night-time development

Keep nabclockd running in normal operation. For a deliberate local test, a physical button click can trigger a native wake-up override; the installed code uses sleep_wakeup_override and clears it when the schedule matches the requested state. For isolated native tests, the administrator can temporarily stop nabclockd over SSH, test wakeup via nc localhost 10543, then restore the service and normal schedule. Do not leave the service stopped in normal operation. Customized schedules before 03:00 use the preceding day. SSH administration uses a separate key; v0.9.0 application SSH is restricted to the Native Adapter, with no sleep/wake operation or exposed Nabd port. Caution: test commands may produce sound, including at night.

### Tests

```bash
cd gateway
uv run --locked python -m unittest discover -s tests -v
uv run --locked python ../scripts/test_music_instruments.py
```

The second test is optional and silent, requires the local SoundFont, FluidSynth, FFmpeg and FFprobe, and returns a nonzero exit code on failure. User validation: 92/92 unit tests and 128/128 instruments on December 5, 2026. Also check supervisor status and rejection of physical commands during sleep.

## Family Access acceptance tests (v0.8.1)

Historical acceptance retained; use v0.9.0 test targets and configuration for a current installation.

In the enki realm, set Offline Session Idle to 90 days, enable Offline Session Max Limited and set Offline Session Max to 365 days. Keep Access Token Lifespan at five minutes, Revoke Refresh Token enabled and Refresh Token Max Reuse at 0. In the enki-chatgpt client, set offline_access to Default and check effective user roles (offline_access and enki:speak). Do not modify the master realm. Check the offline session after reconnecting.

Create family accounts without administrative roles. Obtain their UUIDs from Users > Details. In gateway/.env, replace ENKI_ALLOWED_SUB with ENKI_ALLOWED_SUBS (comma-separated list, no angle brackets). Keep UUIDs and secrets outside Git. Restart with bash stop.sh followed by bash start.sh --public. From gateway, run uv run --locked python -m unittest discover -s tests -v (94 tests passed at the historical milestone; 170 in v0.9.0).

Revocation: remove the role and revoke only the affected user's sessions in Keycloak. To block new invocations without waiting for JWT expiry, also remove the UUID from .env and restart. Keep at least one authorized identity. Test the primary account and the second account independently; do not confuse automatic SSO with authentication of a second identity. Use a separate browser session if needed.

Acceptance status: 94 tests and public startup confirmed by the user, renewal and restart validated for the existing account. A second identity and real-world revocation have not yet been validated: the free family account does not have the custom MCP installation workflow. Do not describe these tests as passed.

## Native Adapter — initial installation and removal

Manual provisioning procedure derived from the qualified configuration; it has not been replayed end-to-end on a fresh Pi. The unencrypted application key enables unattended BatchMode: it is separate from the admin key, tightly restricted and must remain private. Retain an independent administrator SSH session and a backup of sshd_config. Stop the Gateway, confirm Enki is idle and use reserved IPv4 addresses. Do not expose TCP 22 or 10543 to the Internet.

1. On the Mac create a dedicated key (never overwrite an existing key): `ssh-keygen -t ed25519 -f ~/.ssh/enki_adapter_ed25519 -N ''`. Protect the private key with mode 0600. Verify the Pi host key through a trusted administrator channel before recording it in known_hosts; never disable StrictHostKeyChecking.
2. On the Pi create the system account `enki-adapter` (no usable password, /bin/sh shell, /var/lib/enki-adapter home) and dedicated group. On Debian/Buster, for a new account only: `sudo adduser --system --group --no-create-home --home /var/lib/enki-adapter --shell /bin/sh enki-adapter`, then `sudo passwd -l enki-adapter`. Create the home, .ssh and /opt/enki-adapter directories with `sudo install -d -o root -g root -m 755 /var/lib/enki-adapter /var/lib/enki-adapter/.ssh /opt/enki-adapter`; verify ownership of any pre-existing directory. Check for existing accounts or configuration first.
3. Copy the versioned script via administrator SSH to /opt/enki-adapter/native_adapter.py, root:root 0644. Compile with `python3 -m py_compile` as root and compare local/remote SHA-256. Create /opt/enki-adapter/audio-origin, root:root 0644, containing only `http://MAC_LAN_IP:8765` (substitute placeholder).
4. Put the dedicated public key in /var/lib/enki-adapter/.ssh/authorized_keys (root:root 0644) with the options below. Append the Match block to sshd_config or use an included file supported by the installed version; preserve administrator settings.

```text
from="MAC_LAN_IP",restrict,command="/usr/bin/python3 -I /opt/enki-adapter/native_adapter.py" ssh-ed25519 PUBLIC_KEY
```

```text
Match User enki-adapter
    PubkeyAuthentication yes
    AuthenticationMethods publickey
    PasswordAuthentication no
    ChallengeResponseAuthentication no
    PermitTTY no
    PermitUserRC no
    DisableForwarding yes
    ForceCommand /usr/bin/python3 -I /opt/enki-adapter/native_adapter.py
    AuthorizedKeysFile /var/lib/enki-adapter/.ssh/authorized_keys
```

5. Substitute MAC_LAN_IP and PUBLIC_KEY. Validate `sudo sshd -t` and inspect `sudo sshd -T -C user=enki-adapter,host=nabaztag,addr=MAC_LAN_IP` (substitute address). Reload SSH (`sudo systemctl reload ssh` on Buster) only after successful syntax validation, retain the administrator session and test a second admin connection. Verify the adapter grants neither shell nor forwarding.
6. Create the RAM spool and tmpfiles using the 9.6 procedure below. Replace PI_LAN_IP with the reserved Pi address. From the Mac test state only:

```bash
printf '%s\n' '{"operation":"state"}' | ssh -F /dev/null -T \
  -o BatchMode=yes -o IdentitiesOnly=yes -o IdentityAgent=none \
  -o StrictHostKeyChecking=yes -o GlobalKnownHostsFile=/dev/null \
  -o UserKnownHostsFile="$HOME/.ssh/known_hosts" \
  -o ClearAllForwardings=yes -o ConnectTimeout=3 \
  -i ~/.ssh/enki_adapter_ed25519 enki-adapter@PI_LAN_IP
```

7. Configure all seven native flags using gateway/.env.example, start and follow the verified 9.6/9.7 acceptance. Apply the firewall described later with rollback precautions. Wait for any native command to finish before replacing the script (the lock is on its inode). No automatic fallback on failure.

**Removal:** stop Gateway and wait for any native command to finish. Revoke the dedicated authorized key, remove only the added Match block after backup, validate sshd -t and reload while retaining administrator access. Remove adapter files and tmpfiles rule only after inspecting RAM files and confirming no process uses them; remove the dedicated user/group if unused elsewhere. Remove the local dedicated key and its configuration references after backup if needed. Keep the protective firewall unless explicitly restoring it. Do not remove or modify PyNab. Legacy transport requires deliberate flag reconfiguration and separate acceptance.

## Reliability — verified audio acceptance

For an already provisioned restricted adapter, create its RAM spool on the rabbit as administrator:

```bash
sudo install -d -o enki-adapter -g enki-adapter -m 700 /dev/shm/enki-audio
echo 'd /dev/shm/enki-audio 0700 enki-adapter enki-adapter -' | sudo tee /etc/tmpfiles.d/enki-audio.conf
sudo systemd-tmpfiles --create /etc/tmpfiles.d/enki-audio.conf
```

Deploy the versioned adapter to `/opt/enki-adapter/native_adapter.py` as root-owned mode 0644 using the separate administrator connection, when idle. Compare local and remote SHA-256. Keep household addresses, SSH keys and secrets outside Git. For initial SSH provisioning use the preceding Native Adapter section. Stop Gateway and wait for any native command to finish before updating the script.

In gateway/.env set ENKI_NATIVE_STATE, ENKI_NATIVE_AUDIO and ENKI_NATIVE_VERIFIED_AUDIO to on (one definition each). Restart using the normal operating mode. From the repository root:

```bash
(cd gateway && uv run --locked python -m unittest discover -s tests)
(cd native && python3 -m unittest discover -s tests)
bash status.sh
```

In v0.9.0: 170 + 71 tests; at milestone 9.6: 153 + 64. Through the restricted SSH identity, submit an invalid verified_audio request (invalid token/digest): expect rejected/invalid_request; state must remain queryable. When awake and idle, test short and long speech through MCP; expect completed with “Audio integrity verified on Enki and native processing completed; not independent physical confirmation.” Confirm audible playback manually. As administrator check `sudo ls -la /dev/shm/enki-audio` after completion; expect no residual audio. Never automatically retry unknown. Combined choreography is not covered by this acceptance. These checks passed on December 5, 2026.

## Reliability — verified expression acceptance (milestone 9.7)

Deploy the adapter supporting verified_expression using the 9.6 procedure, then verify its SHA-256 and run the native tests (71 at this milestone). With the Gateway stopped, verify that a structured expression with an insufficient declared audio duration or a raw animation opcode is rejected, and that state remains queryable. Enable ENKI_NATIVE_VERIFIED_EXPRESSION=on in gateway/.env along with ENKI_NATIVE_VERIFIED_AUDIO=on and ENKI_NATIVE_ANIMATION=on and their existing native prerequisites. Restart normally. Run the Gateway suite (170 expected in v0.9.0; 160 passed at milestone 9.7 including the explicit-gain regression test).

Through MCP test spoken expression with LEDs/ears, instrumental music with musical_animation, background music with speech, and outro with music-relative animation. Require explicit verified completion and confirm audible/visible behavior separately. Music volume is the requested amplitude gain in every placement (0.05–1), with no extra background reduction. Refresh MCP tool discovery after updating the server description. Check the RAM spool is empty after completion. The physical checks passed December 5–6, 2026. The extra gain regression test and refreshed tool discovery were subsequently confirmed. No PyNab change or new service is required.

## Security operations — qualified configuration (December 6, 2026)

Use the reference `gateway/.env.example` with actual reserved LAN addresses and all seven native flags on. Install the restricted adapter first; the SSH key and known_hosts must be locally configured. Keep `.env`, `.api-key`, private key and known_hosts at 0600 and runtime directory 0700. Do not copy household settings or credentials to Git. The adapter directory is root-owned; the dedicated user has a locked password, root-owned authorized_keys with source-IP restriction, restrict and forced command `/usr/bin/python3 -I /opt/enki-adapter/native_adapter.py`. Effective sshd settings disallow password/keyboard-interactive authentication, TTY, user rc and forwarding. RAM spool is recreated by tmpfiles with mode 0700 and adapter ownership.

Qualified Mac environment (observed, not universal minimum requirements): macOS 26.6.2, uv 0.13.10, Python 3.12.16 for both isolated environments, Caddy 2.11.9, FFmpeg 9.1, FluidSynth 2.6.3, OpenJDK 25.0.5.1, Keycloak 26.8.2, PostgreSQL 17.12. Gateway uses `uv sync --locked --managed-python --python 3.12.16`. Kokoro's upstream lock differs from the physically qualified package set; do not blindly sync it. The local pre-migration snapshot `~/kokoro-py3128-packages.txt` was restored using `uv pip sync` into a fresh 3.12.16 environment; 134 packages passed compatibility checks and the freeze comparison was unchanged after startup. The current 134-distinct-distribution inventory is now versioned under requirements/ (see [EXTERNAL_COMPONENTS.md](EXTERNAL_COMPONENTS.md)), with a fresh-environment preparation recipe and read-only version checker. A fresh checkout and virtual environment were reconstructed successfully on the reference Mac, with all 134 versions matching and uv pip check passing. spaCy 3.8.5 was reported as yanked for incorrectly specified Python 3.13 support; the reference uses Python 3.12.16. This remains a version snapshot, not an artifact-hash lockfile or a qualified clean-machine installation. The separate real synthesis check passed on December 6, 2026 in the reconstructed environment after downloading and verifying the model: HTTP 200, non-silent MP3 (58,028 bytes, 3.62 seconds at 24 kHz), with backend logs showing MPS. See EXTERNAL_COMPONENTS.md for evidence and limitations. This isolated synthesis check alone does not qualify actual supervisor startup or physical playback; the subsequent cutover acceptance is documented below. The local reference model/configuration and voice digests match the pinned upstream values; the accompanying SoundFont license was inspected. Gateway dependency check covered 33 packages. Python vulnerability scans covered installed indexed packages, not local/unindexed packages (Enki Gateway, Kokoro-FastAPI and en-core-web-sm). No comprehensive OS/native/Java CVE assessment.

### Raspberry Pi firewall installation and rollback

This is a deployment procedure, not an automatic installer. Qualified on the Pi Zero W / Buster with iptables 1.8.2 nf_tables. Do not replace an existing firewall blindly. Inspect existing rules and services, use an administrator session from the reserved Mac, retain console access if possible, and back up both rule sets once before changes. Do not overwrite the original backup during a later run. Replace the IPv4 placeholders with your actual Mac address and subnet; adapt wlan0 if needed. No Pi port should be forwarded from WAN. Keep the existing PyNab UI accessible on the local IPv4 subnet.

```bash
sudo install -d -m 700 /root/enki-firewall-backup /etc/enki-firewall
sudo sh -c 'umask 077; set -C; iptables-save > /root/enki-firewall-backup/ipv4.rules'
sudo sh -c 'umask 077; set -C; ip6tables-save > /root/enki-firewall-backup/ipv6.rules'
```

If a backup exists or any command fails, do not proceed until both backups have been inspected. Noclobber redirection avoids overwriting existing files.

Save the following IPv4 and IPv6 rule sets as root in /etc/enki-firewall/ipv4.rules and ipv6.rules, and the systemd unit below in /etc/systemd/system/enki-firewall.service.

```text
# IPv4 template: substitute MAC_LAN_IP and LAN_CIDR before use.
*filter
:INPUT DROP [0:0]
:FORWARD DROP [0:0]
:OUTPUT ACCEPT [0:0]
-A INPUT -i lo -j ACCEPT
-A INPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
-A INPUT -m conntrack --ctstate INVALID -j DROP
-A INPUT -i wlan0 -p udp --sport 67 --dport 68 -j ACCEPT
-A INPUT -i wlan0 -s MAC_LAN_IP/32 -p tcp --dport 22 -j ACCEPT
-A INPUT -i wlan0 -s MAC_LAN_IP/32 -p tcp --dport 8080 -j ACCEPT
-A INPUT -i wlan0 -s LAN_CIDR -p tcp --dport 80 -j ACCEPT
-A INPUT -i wlan0 -s LAN_CIDR -p icmp --icmp-type echo-request -j ACCEPT
COMMIT
```

```text
# IPv6
*filter
:INPUT DROP [0:0]
:FORWARD DROP [0:0]
:OUTPUT ACCEPT [0:0]
-A INPUT -i lo -j ACCEPT
-A INPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
-A INPUT -m conntrack --ctstate INVALID -j DROP
-A INPUT -p ipv6-icmp -j ACCEPT
-A INPUT -i wlan0 -p udp --sport 547 --dport 546 -j ACCEPT
COMMIT
```

```ini
[Unit]
Description=Enki Raspberry Pi network firewall
DefaultDependencies=no
After=local-fs.target
Before=network-pre.target shutdown.target
Wants=network-pre.target
Conflicts=shutdown.target
[Service]
Type=oneshot
ExecStart=/bin/sh -c '/usr/sbin/iptables-restore < /etc/enki-firewall/ipv4.rules'
ExecStart=/bin/sh -c '/usr/sbin/ip6tables-restore < /etc/enki-firewall/ipv6.rules'
RemainAfterExit=yes
[Install]
WantedBy=multi-user.target
```

Create /etc/enki-firewall/rollback.sh as root:

```sh
#!/bin/sh
set -e
/usr/sbin/iptables-restore < /root/enki-firewall-backup/ipv4.rules
/usr/sbin/ip6tables-restore < /root/enki-firewall-backup/ipv6.rules
```

Test both rule sets and schedule automatic rollback before applying either:

```bash
sudo chmod 600 /etc/enki-firewall/ipv4.rules /etc/enki-firewall/ipv6.rules
sudo chmod 700 /etc/enki-firewall/rollback.sh
sudo sh -c 'iptables-restore --test < /etc/enki-firewall/ipv4.rules'
sudo sh -c 'ip6tables-restore --test < /etc/enki-firewall/ipv6.rules'
sudo systemd-run --unit=enki-firewall-rollback --on-active=15min /etc/enki-firewall/rollback.sh
```

Confirm the timer is active before applying the rules; stop if any preceding command failed. Do not apply without scheduled rollback.

```bash
sudo systemctl is-active enki-firewall-rollback.timer && \
  sudo sh -c 'iptables-restore < /etc/enki-firewall/ipv4.rules' && \
  sudo sh -c 'ip6tables-restore < /etc/enki-firewall/ipv6.rules'
```

From a new Mac SSH session verify ports 22, 80 and 8080; verify 4369, native 10543, database and other internal ports are blocked. From another LAN device verify the web UI on 80 works and 8080 is blocked. Check IPv6 inbound SSH is blocked. Verify normal PyNab behavior and an explicitly requested Enki command. Only after these checks enable persistence and cancel rollback:

```bash
sudo systemd-analyze verify /etc/systemd/system/enki-firewall.service
sudo systemctl daemon-reload
sudo systemctl enable --now enki-firewall.service
sudo systemctl status enki-firewall.service
```

Verify both ExecStart commands succeeded and the rules are active before canceling rollback.

```bash
sudo systemctl stop enki-firewall-rollback.timer
```

Reboot the Pi, then verify the service is enabled and active (exited), both filter policies and RAM spool permissions, fresh SSH connectivity, denied ports and physical expression after waking if scheduled asleep. If restoring the previous policy, disable persistence before restoring both saved rule sets (this may reopen insecure ports; keep the Pi isolated from WAN):

```bash
sudo systemctl disable --now enki-firewall.service
sudo /etc/enki-firewall/rollback.sh
```


### Audio spool and public access checks

On the Mac, inspect only directory metadata: `find "${TMPDIR:-/tmp}" -maxdepth 1 -type d -name 'enki-private-*' -exec ls -lad {} \;`. An active directory has mode 0700 and .owner.lock mode 0600. After a normal stop it disappears. An orphan created by the marked-spool protocol is eligible after all entries are at least 900 seconds old and is checked every 60 seconds while the Gateway runs. Inspect old unmarked directories only with all relevant Gateway instances stopped; use rmdir for empty directories, never a broad recursive delete. Do not replay old commands. Pi RAM cleanup is request-triggered, not periodic.

Run the Gateway and native suites (170 and 71 in v0.9.0; 169 and 71 at the security audit milestone). Check public metadata returns 200, admin/internal routes 404, anonymous and invalid-bearer POST /mcp 401 with WWW-Authenticate. Check Server and Alt-Svc are absent on tested public responses. Use the actual public hostname and a separate mobile network for external checks. Confirm playback manually only with Enki awake and idle; an asleep rejection is expected. See architecture for residual risks.

## Final v0.9.0 acceptance

December 6, 2026: targeted resilience and operations review, HTTP 200 health check, dependency health check fix and associated regression test. 170 Gateway/MCP tests and 71 Native Adapter tests passed (241 total). Prior physical acceptance remains applicable. Not every failure scenario was reproduced on hardware.

## Generic distribution qualification

December 6, 2026 cutover acceptance: the independent source tree started with `bash start.sh --public` on the reference infrastructure (six running services; no DNS Updater). `/v1/health` returned `status: ok` for gateway, enki, speech and music. All 134 Kokoro versions still matched after startup. The existing remote MCP connection returned idle, available and commands enabled, with no physical command submitted. Subsequent remote MCP physical acceptance passed: speech alone, original instrumental music and speech followed by a synchronized original musical outro. All three returned completed with explicit audio integrity verification; the user confirmed complete playback, music placement, LED changes, ear movements and return to the initial state. An initial invalid music request returned HTTP 422 before the corrected composition succeeded. No automatic retry of an uncertain physical outcome was involved. After physical acceptance, `/dev/shm/enki-audio` was empty, mode 0700, owner and group enki-adapter. All 19 HTTPS checks with TLS verification enabled passed from the home-network Mac: 14 forbidden paths returned 404 (root, administration, master realm, documentation, REST endpoints and metrics), three public metadata endpoints returned 200 (MCP resource, OIDC discovery and JWKS), and two MCP tools/list requests returned 401 (missing and invalid token). A separate mobile-network check was then confirmed by the user: Wi-Fi disabled, public MCP resource metadata and OIDC discovery accessible, /admin/ and /docs returning Not found. This targeted browser check is not an exhaustive external exposure assessment.

All three Caddyfiles were adapted successfully on December 6, 2026 with synthetic settings. Two formatting warnings, no syntax error. To also check the public HTTPS configuration's adapted JSON structure, run from the root:

```bash
python3 scripts/check_caddy_config.py
```

This check passed on December 6, 2026 with Caddy on the reference Mac: expected hostname/listener, HTTP/1.1 and HTTP/2, two MCP routes, seven identity path patterns, loopback upstreams, forwarded headers, disabled admin API, Server header removal and default 404. This static check does not start Caddy or exercise actual requests, authentication or TLS. It is separate from the 254 automated tests and requires Caddy to be installed.


All three suites were run separately on macOS on December 6, 2026: 254 tests passed. Use `bash test.sh` to reproduce them without hardware. The isolated runner subsequently passed all 254 tests on macOS; the first Ubuntu GitHub Actions workflow (commit ee1b65a) also succeeded. The static Caddy check, public HTTPS startup without DNS Updater, existing remote MCP access and physical acceptance on the reference infrastructure also passed. Standalone local/OAuth-only startup, comprehensive external exposure assessment and live optional DNS operations are distinct checks; no DNS write is required for qualification. Automated tests require no real DNS changes.
