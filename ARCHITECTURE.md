# Enki — Software Architecture

[English](ARCHITECTURE.md) | [Français](ARCHITECTURE_FR.md)

Reference: v0.9.0 — Reliability, final acceptance on December 6, 2026 (241 automated tests passed on the reference installation). The generic distribution subsequently passed 254 automated tests (including 13 configuration/DNS tests); end-to-end acceptance of its deployment remains outstanding. The following sections describe the distribution code; dated acceptance sections preserve historical evidence.

## 1. Overall architecture

```mermaid
flowchart TD
  subgraph MAC["Mac — macOS"]
    I["MCP Inspector — browser + Node.js proxy"]
    M["Enki MCP Server — Python / FastMCP"]
    G["Enki Gateway — FastAPI / Uvicorn / Pydantic"]
    K["Kokoro-FastAPI — Kokoro v1 / PyTorch"]
    F["FFmpeg / FFprobe — audio processing"]
    FS["FluidSynth / SoundFont"]
    G -->|"MIDI"| FS --> F
    A["AudioHandler — ThreadingHTTPServer"]
    S["Private temporary storage"]
    SUP["start.sh / supervise.py"]
    I -->|"MCP stdio or Streamable HTTP :8001"| M
    KC["Production Keycloak — :8081"]
    DB["PostgreSQL 17 — loopback:5432"]
    KC --> DB
    RP["Caddy — LAN:8443"]
    RP --> KC
    RP --> M
    D["DNS Updater — optional"]
    I -->|"OAuth"| KC
    M -->|"JWKS / JWT validation"| KC
    SUP -.-> M
    SUP -.-> KC
    SUP -.-> D
    M -->|"REST / Bearer / localhost:8000"| G
    G -->|"HTTP / JSON / localhost:8880"| K
    K -->|"Raw MP3"| G
    G -->|"Subprocess"| F
    F -->|"Normalized MP3"| S
    G -->|"Token registry / shared memory"| A
    A --> S
    SUP -.->|"Lifecycle"| G
    SUP -.->|"Lifecycle"| K
  end
  subgraph RABBIT["Nabaztag — home network"]
    NA["Native Adapter — SSH forced command"]
    RAM["/dev/shm/enki-audio"]
    N["NabBlockly — HTTP 8080 (legacy)"]
    W["NabWeb — HTTP 80"]
    P["PyNab / nabd"]
    OS["Raspbian Buster / Raspberry Pi Zero W ARMv6"]
    H["TagTagTag 2019 board"]
    NA -->|TCP 10543 loopback| P
    NA --> RAM
    P --> RAM
    N --> P --> OS --> H
    W --> P
    H --> SP["Speaker"]
    H --> LED["LEDs"]
    H --> E["Ears"]
    H --- MIC["Microphone — out of scope"]
  end
  G -->|"SSH 22 / JSON"| NA
  G -->|"HTTP 80 / independent state"| W
  G -.->|"HTTP 8080 / explicit legacy mode"| N
  NA -->|"HTTP GET 8765 / SHA-256"| A
  P -.->|"HTTP GET / legacy"| A
  D -->|"Outbound HTTPS / network checks"| GD["Gandi LiveDNS + ipify"]
  C["ChatGPT"] -->|"HTTPS 443"| NAT["Home router NAT TCP 443 to 8443"] --> RP
```

Public mode exposes only Caddy through TCP NAT from 443 to 8443, with a Let's Encrypt certificate obtained using TLS-ALPN-01. MCP and Keycloak remain bound to loopback. Caddy denies routes outside its allowlist.

## 2. Component inventory

| Component | Technology | Responsibility | Origin |
|---|---|---|---|
| Keycloak | Java / OIDC | Identity provider (production, PostgreSQL) | External |
| Caddy | HTTPS reverse proxy | ACME TLS and route filtering | External |
| PostgreSQL | PostgreSQL 17 | Durable Keycloak storage | External |
| DNS Updater | Python / HTTPX / macOS Keychain | Checking and conditionally updating a Gandi A record | Project |
| MCP Inspector | Node.js / npm | MCP test client and proxy | External |
| Enki MCP Server | Python / MCP SDK / FastMCP | Six physical capabilities and one read-only state tool | Project |
| Enki Gateway | Python / FastAPI | Command governance and orchestration | Project |
| Uvicorn | ASGI | Gateway HTTP server | External |
| Pydantic | Python | Input validation | External |
| HTTPX | Python | Outbound HTTP calls | External |
| AudioHandler | ThreadingHTTPServer | Restricted audio distribution, tokens and expiry | Project |
| Kokoro-FastAPI | Python / FastAPI | Speech synthesis interface | External |
| Kokoro v1 | PyTorch | Speech model, French voice ff_siwis | External |
| MTL encoder | Python | Bounded LED and ear timeline, without I/O | Project |
| MIDI encoder and music rendering | Python / FluidSynth / SoundFont | Original compositions, mixing and synchronization | Project / external |
| Private audio storage | Python / flock | Per-instance directory, token and orphan cleanup | Project |
| FFprobe | Native binary | Audio duration measurement | External |
| FFmpeg | Native binary | Default +12 dB gain, limiter, mono, 44.1 kHz, 64 kbit/s MP3 | External |
| Supervisor | Bash / Python | Service startup, readiness and shutdown | Project |
| Native Adapter | Python 3 / restricted SSH | Local validation, verified download, MTL encoding and Nabd execution | Project |
| Native Transport | Python / OpenSSH | Bounded SSH invocation and outcome validation | Project |
| NabWeb | PyNab / HTTP | Independent state corroboration | External |
| NabBlockly | Embedded software | Historical HTTP command interface (explicit mode) | External |
| PyNab / nabd | Python | Sequence management and rabbit control | External |
| Raspbian Buster | ARMv6 Linux | Embedded Pi Zero W operating system | External |
| uv | Python package manager | Dependencies and isolated environments | External |

## 3. Call flow

### Reference native path

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant M as MCP Server
    participant G as Gateway
    participant W as NabWeb
    participant A as AudioHandler
    participant N as Native Adapter
    participant P as Nabd
    C->>M: Tool call
    M->>G: POST REST + Bearer
    Note over G: Validation, disable switch, lock, rate limit
    G->>N: SSH state
    N->>P: TCP 10543 state
    P-->>N: state
    N-->>G: state
    G->>W: GET /system-info/
    W-->>G: state
    Note over G: Matching idle state; generation, mixing, padding, size and SHA-256
    G->>N: SSH state
    N-->>G: state
    G->>W: GET /system-info/
    W-->>G: state
    Note over G: Matching idle state required again
    G->>A: Temporary token
    G->>N: SSH verified_audio / verified_expression
    N->>P: Idle check
    N->>A: GET /audio/TOKEN.mp3
    A-->>N: MP3
    Note over N: Size, SHA-256, private RAM spool
    N->>P: Idle recheck then local sequence
    P-->>N: Correlated response
    N-->>G: status / request_id / audio_verified
    G-->>M: status / message_id / detail
    M-->>C: MCP result
    Note over G,N: No automatic replay or fallback
```

### Explicitly configured legacy path

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant M as MCP Server
    participant G as Gateway
    participant K as Kokoro
    participant F as FFmpeg
    participant A as AudioHandler
    participant E as Enki
    C->>M: tools/call enki_speak(text)
    M->>G: POST /v1/speech + Bearer
    Note over G: Authentication, validation, disable switch, lock, rate limit
    G->>K: POST /v1/audio/speech
    K-->>G: Raw MP3
    G->>F: Audio normalization
    F-->>G: Temporary MP3
    Note over G: FFprobe measures audio duration
    G->>A: Register token and 600 s expiry
    G->>E: PUT /api/command with .mp3 URL
    alt HTTP 2xx
        E-->>G: Positive response
        G-->>M: submitted + message_id
    else Uncertain response after possible submission
        G-->>M: unknown + message_id + warning
    end
    M-->>C: MCP result
    E->>A: GET /audio/TOKEN.mp3
    A-->>E: MP3 if IP and token authorized
    Note over E: Physical playback
```

### Results and errors

- `completed`: correlated native completion; verified operations require explicit audio_verified=true. No independent acoustic proof or human receipt.
- `submitted`: positive legacy NabBlockly acknowledgment, not proof of execution.
- `rejected`, `failed`, `canceled`, `expired`: refusal, failure, cancellation or expiration reported by transport; no cancellation tool is exposed.
- `unknown`: uncertain outcome; never replay automatically. May lack message_id when the Gateway response is lost.
- HTTP 401: absent/invalid REST key; 409: known non-idle state; 422: validation; 429: lock or rate limit; 503: disabled or unknown/unreachable state; 502: identified audio-path failure before possible submission. Non-200 HTTP responses become generic MCP errors. Transport errors and some invalid JSON responses become unknown; not all malformed shapes are covered.

## 4. Interfaces and protocols

| Interface | Protocol | Port / transport |
|---|---|---|
| Browser to Inspector | Local HTTP | Observed default 6274 |
| Inspector to MCP Server | MCP / JSON-RPC 2.0 | stdio or 127.0.0.1:8001/mcp (OAuth) |
| Inspector / MCP to Keycloak | OAuth / OIDC / JWKS | 127.0.0.1:8081 |
| DNS Updater to Gandi / ipify | Outbound HTTPS | 443 |
| MCP Server to Gateway | REST / JSON / Bearer | 127.0.0.1:8000 |
| Gateway to Kokoro | OpenAI-compatible HTTP API / JSON | 127.0.0.1:8880 |
| Gateway to FFmpeg | Subprocess | Local |
| Gateway to AudioHandler | Shared memory and files | Same process |
| Gateway to Native Adapter | SSH, bounded JSON over stdin/stdout | TCP 22, dedicated key |
| Native Adapter to Nabd | Native JSON protocol | 127.0.0.1:10543 |
| Gateway to NabWeb | HTTP GET /system-info/ | TCP 80, corroboration |
| Gateway to NabBlockly (legacy) | HTTP PUT / form URL encoded | Enki:8080 |
| Native Adapter (or Nabd in streaming mode) to AudioHandler | HTTP GET / MP3 | Mac LAN:8765 |

Actual home network IP addresses are in unversioned local configuration. Gateway and Kokoro are bound to localhost. The audio server listens on the configured LAN IP of the Mac. In stdio mode, the MCP SDK uses the standard streams of the process launched by its client. In HTTP mode, MCP and Keycloak remain bound to loopback. Inspector has its own test proxy.

## 5. Trust boundaries

```mermaid
flowchart TB
    CLOUD["Internet / ChatGPT"]
    subgraph LAN["Home network"]
      subgraph MAC["Mac"]
        subgraph LOCAL["Local boundary"]
          M["MCP stdio / HTTP 8001 OAuth"]
          KC["Keycloak 8081 — production"]
          M --> KC
          G["REST 8000 / Bearer"]
          K["Kokoro 8880"]
          F["FFmpeg"]
          M --> G --> K
          G --> F
        end
        A["Audio 8765 / source IP + token"]
      end
      subgraph PI["Raspberry Pi — local firewall"]
        NA["Native Adapter / SSH 22"]
        P["Nabd / loopback 10543"]
        E["NabBlockly 8080 / legacy"]
        W["NabWeb 80"]
        NA --> P
        E --> P
      end
      G -->|"SSH / dedicated key"| NA
      G -->|"HTTP 80"| W
      G -.->|"HTTP 8080 / legacy"| E
      NA -->|"HTTP / token + integrity"| A
    end
    CLOUD -->|"HTTPS 443 via NAT"| RP["Caddy LAN 8443"]
    RP --> M
    RP --> KC
```

The NabBlockly API remains unauthenticated: the Gateway controls only commands that pass through it. The Pi web UI is not part of the public MCP interface. On the qualified firewall configuration only the reserved Mac can reach NabBlockly 8080; the LAN web UI on port 80 remains unauthenticated. IP filtering and tokens neither secure the entire Nabaztag nor encrypt its traffic. LAN addresses must remain stable.

### 5.1 Native Adapter — embedded technical proxy

The `native/native_adapter.py` component runs on the Raspberry Pi on demand over SSH, with no additional daemon or listening port. `gateway/native_transport.py` is its client. The Gateway retains domain governance; the proxy translates a restricted contract into local Nabd sequences without exposing Nabd to the network. PyNab, sleep and autonomous services remain unmodified.

| Operation | Fields in addition to operation | Purpose |
|---|---|---|
| state | none | Read state |
| leds | colors, duration | Bounded LEDs |
| ears | left, right, duration | Bounded ears |
| animate | animation, duration | Structured timeline |
| audio | token, duration | Explicit legacy streaming |
| verified_audio | token, duration, size, sha256 | Download and verify before playback |
| verified_expression | token, duration, size, sha256, animation, animation_duration | Verified audio and local MTL in one sequence |
| blue_test | none | Historical commissioning test |

One newline-terminated UTF-8 JSON request (32 KiB maximum), one JSON response on stdout. No arbitrary shell, caller-supplied audio path, arbitrary URL or raw MTL. Token length 43 characters, lowercase hexadecimal SHA-256, size 1 byte to 2 MiB, positive audio duration up to 240 s. Animation is limited to 120 events and 60 active seconds, with ear-settling constraints. HTTP origin comes from a local root-owned file; redirects are not accepted. The common native lock is taken on the installed script. Execution results carry a correlated request_id and status completed, canceled, expired, failed, rejected or unknown; verified audio completion requires audio_verified=true. Early rejections may have no ID. No result independently proves acoustic playback. Installation and removal are described in [STARTUP.md](STARTUP.md).

## 6. Repository and installation layout

```text
Enki/
├── README*.md, ARCHITECTURE*.md, STARTUP*.md
├── start.sh, status.sh, stop.sh, test.sh
├── scripts/
│   ├── supervise.py
│   ├── deployment_config.py
│   ├── run_tests.py
│   ├── dns_updater.py
│   ├── test_music_instruments.py
│   └── tests/
├── proxy/
│   ├── Caddyfile.public
│   ├── Caddyfile.local
│   └── Caddyfile.tls-test
├── gateway/
│   ├── gateway.py                  REST and audio server
│   ├── mcp_server.py, mcp_auth.py, auth_config.py
│   ├── native_transport.py, nabweb.py
│   ├── private_spool.py
│   ├── choreography.py
│   ├── music.py, music_models.py, music_renderer.py
│   ├── pyproject.toml, uv.lock, .python-version
│   ├── .env.example
│   └── tests/
└── native/
    ├── native_adapter.py
    └── tests/
```

Outside Git: .runtime/, gateway/.env, gateway/.api-key, gateway/.speech-disabled, gateway/.venv/, Kokoro-FastAPI/ and its models/environment, music/soundfonts/ and temporary audio directories. On the Pi: /opt/enki-adapter/native_adapter.py and audio-origin, restricted SSH account/key, /dev/shm/enki-audio (tmpfiles) and local firewall. Git does not automatically install these deployment elements.

The supervisor starts Kokoro and Gateway by default; --oauth adds PostgreSQL, Keycloak and MCP HTTP; --dns or --dns-apply adds the DNS Updater. --public adds OAuth and Caddy; Gandi DNS monitoring requires --dns (read-only) or --dns-apply (conditional writes). The stdio client retains its own process. Kokoro and Gateway environments are isolated. Check the versioned lockfile for consistency before tagging.

## 7. Governance and security

The reference configuration enables seven native flags: STATE, LEDS, EARS, ANIMATION, AUDIO, VERIFIED_AUDIO, VERIFIED_EXPRESSION (ENKI_NATIVE_ prefix). Code defaults remain off for compatibility; use the .env.example template. LEDS/EARS/ANIMATION/AUDIO require STATE; VERIFIED_AUDIO requires AUDIO; VERIFIED_EXPRESSION requires VERIFIED_AUDIO and ANIMATION. No automatic fallback. Public mode uses ENKI_PUBLIC_HOST, validates the HTTPS issuer and MCP audience/resource against that hostname, and requires an explicitly configured OAuth client. The supervisor passes the hostname to Caddy; Keycloak must be configured consistently. DNS management is optional; when enabled, ENKI_DNS_ZONE and ENKI_DNS_RECORD must identify the public hostname. See the operations guide.

| Protection | Responsible component |
|---|---|
| Explicit consent to command Enki | MCP client / agent (must be enforced) |
| Usage descriptions | MCP Server |
| Input validation | MCP SDK and Gateway |
| Bearer authentication | Gateway |
| HTTP OAuth JWT | MCP: RS256, issuer, audience, client, authorized subject, expiry, Bearer type and enki:speak role |
| DNS safeguard | Local router MAC, physical interface, IPv4 routes, double check before write |
| Rate limiting | Gateway: 5 s after a definite native outcome; additional conservative reservation for uncertain outcomes; legacy mode reserves at least nominal duration |
| Concurrency | Gateway: one shared lock for all commands |
| Local disabling | Gateway and AudioHandler |
| MP3 access | AudioHandler: Enki IP + random token |
| Expiry | AudioHandler: 600 s |
| MP3 deletion | Gateway: expiry, normal shutdown and marked-orphan cleanup; adapter: RAM and request-triggered cleanup |
| Native transport | Restricted SSH, independent validation and local lock |
| Audio integrity | SHA-256 and size checked on Pi before playback |
| Normal TTS log privacy | Kokoro: API_LOG_LEVEL=WARNING |
| Hugging Face | HF_HUB_OFFLINE=1 and HF_HUB_DISABLE_TELEMETRY=1 for Kokoro |
| Service shutdown | Supervisor |
| Network isolation | Local bindings, router, Caddy filtering and Pi IPv4/IPv6 firewall |

Text is limited to 2,000 characters and final audio to 240 seconds. The OAuth role enki:speak authorizes all seven MCP tools (six physical capabilities and state), without per-tool permissions. Local stdio relies on local host access and the REST key, not OAuth. Voice and audio settings are managed by the Gateway. The audio token is a temporary secret distinct from the REST key. MCP descriptions do not constitute technical authorization. The disable switch does not guarantee interruption of playback already underway. Kokoro warnings and exceptions may still contain sensitive data; an abrupt shutdown may leave temporary files. This project adds no microphone access.

### OAuth and DNS: current limitations

The enki realm uses a configured confidential OAuth client (e.g. enki-chatgpt), PKCE S256, MFA, enki:speak role and an explicit subject UUID allowlist. Public HTTPS issuer and exact MCP resource audience, JWKS over loopback. The SDK's resource validation is disabled in favor of explicit JWT audience checking. Five-minute access tokens, refresh token rotation; revocation of already issued access tokens is not immediate. Production Keycloak with PostgreSQL 17, local administration only; database secret in macOS Keychain. Caddy allows MCP, metadata and necessary OAuth routes and denies the rest. Public mode periodically checks the physical interface, home router MAC and availability of the reserved LAN address; this safeguard does not guarantee instantaneous isolation. Without the DNS Updater it does not depend on Gandi or ipify and does not check routes to those services.

The DNS Updater uses the Gandi token stored in macOS Keychain. Optional service: read-only with --dns, writes only with --dns-apply, to the existing single-value A record configured by ENKI_DNS_ZONE and ENKI_DNS_RECORD, preserving TTL. For DNS operations, routes to Gandi and ipify are checked before access and again before a write. Monitoring every 300 seconds is optional. Routes and MAC addresses are safeguards against moving networks, not cryptographic proof or exhaustive VPN detection. A real IP change and Gandi write remain to be validated. The token may have broader permissions than the record targeted by the code.

### Response timeouts

Kokoro: 240 s HTTPX timeout; FluidSynth: 60 s; each FFmpeg: 30 s; FFprobe: 15 s. MCP to Gateway: 5 s connect, 600 s read for commands; state 2 s connect, 10 s read. SSH: 3 s connect, up to 8 s lock wait, 8 s state invocation; verified audio/expression invocation: audio duration +70 s; silent operations use nominal duration +25 s. Legacy NabBlockly: 5 s connect, nominal duration +30 s read. Native download has a 30 s budget checked between reads and a 5 s socket timeout; not an absolute end-to-end guarantee. After an uncertain verified audio result, Gateway reserves until the later of the result or invocation start + audio duration +65 s, then applies the 5 s margin. Uncertain silent native commands use nominal duration +15 s before the margin; native streaming uses audio duration +25 s before the margin. Audio tokens remain available until expiry for uncertain audio outcomes. Client limits may be shorter. HTTPX timeouts are per phase/inactivity. No text, token or audio URL is deliberately added to Gateway error logs.

Hugging Face offline mode was tested with preinstalled models, including speech. It does not guarantee absence of all outbound traffic (notably uv). Model integrity and Kokoro environment reproducibility also depend on the external repository and locally installed models.

## 8. Domain capabilities and expression contract

The v0.9.0 reference API exposes six physical POST capabilities and one read-only GET state tool:

| REST | MCP | Responsibility |
|---|---|---|
| /v1/speech | enki_speak | Speech only |
| /v1/leds | enki_set_leds | Five LEDs |
| /v1/ears | enki_move_ears | Two ears |
| /v1/animate | enki_animate | Silent timeline |
| /v1/music | enki_play_music | Original musical composition, with optional choreography |
| /v1/express | enki_express | Speech with music and/or synchronized choreography |
| /v1/state | enki_get_state | State, availability and command enablement (read-only) |

The six physical capabilities share the lock, REST authentication and local disable switch. State queries are authenticated but trigger no physical action. Left/right coordinates are anatomical, from Enki's perspective: left ear motor 1, right motor 0; left LED 1, right LED 3. Angles are rounded to the nominal 11.25-degree step, between 0 and 90 degrees. Colors use #RRGGBB. The direct LEDs endpoint requires all five individually named colors; in timeline events, all is mutually exclusive with individual names.

An animation contains 1–120 strictly ordered events on a 100 ms grid, before the active end (1–60 s). Omitted states are retained throughout the timeline. Changes to the same ear must be separated by at least 2 s, including the automatic return. LEDs used are switched off and ears moved are returned to vertical at the end of the timeline, followed by 10 s of stabilization when ears are used. The basic ears endpoint retains its 3 s return delay. Animations are encoded into MTL locally, without accepting raw opcodes or external resources.

Express validates the timeline before synthesis, measures the MP3, calculates its active duration (at least 2 s after the last event, at most 60 s), then adds silence if needed to cover choreography and stabilization. In the reference native configuration, the Gateway sends the final MP3 metadata and structured timeline to the Native Adapter, which verifies the audio and constructs one Nabd sequence item with local audio and choreography. Synchronization is nominal, not physical confirmation or word-level alignment. The combined REST test succeeded; full MCP acceptance testing after anatomical correction was confirmed by the user on December 4, 2026.

The speech engine and hardware interfaces can be replaced behind the API contracts, subject to adaptations. Consumers do not need to know about FFmpeg, IP addresses or PyNab internals.

REST speech also accepts speed (0.5–2) and volume_db (0–12 dB, default +12); MCP speech exposes text only. Music is composed as structured MIDI notes and rendered locally by FluidSynth and FFmpeg. Optional musical choreography is expressed in beats. Express supports intro, background or outro accompaniment and a seconds-based or music-relative timeline, never both. Explicit music gain (0.05–1.0, default 1.0) applies equally to all placements. Background starts with speech, plays once without looping, and the mix retains the longer of the two tracks. Notes use note, beat, duration and velocity (default 80), the 1/480-beat grid and General MIDI instrument names; overlapping identical pitches on one track are rejected. See Musicality and Reliability for details and limits.

## 9. Validation limitations

See the December 6, 2026 security acceptance at the end of this document for residual risks and audit limitations.

## 10. Architectural principles and Smart Proxization

| Concept | Enki |
|---|---|
| Represented entity | Enki |
| Domain proxy / control point | Enki Gateway |
| Capabilities | Speak, illuminate, move, animate, play music, express and read state |
| Embedded technical proxy | Native Adapter (Native Transport client) |
| Technical backends | Nabd/PyNab, NabWeb, Kokoro, FluidSynth, FFmpeg; NabBlockly in legacy mode |
| Governance | Authentication, validation, rate limiting, lock and disabling |
| Agent interface | MCP Server |
| Intelligent consumer | ChatGPT |

Models reason. MCP exposes capabilities. APIs govern and orchestrate. Systems execute.

See also [STARTUP.md](STARTUP.md) for operations.

## Extension v0.7.0 — Musicality

Historical acceptance: test counts and configuration at that milestone are not the v0.9.0 acceptance targets.

The music.py module exclusively encodes structured compositions as format 1 MIDI (128 GM programs, 1–8 tracks, 1,024 total notes, 40–240 BPM, 60 nominal seconds). No music catalog or downloads. music_renderer.py renders locally using FluidSynth and a SoundFont, then FFmpeg (mono 44.1 kHz, 64 kbit/s MP3) and FFprobe. Intermediate files are temporary. Intro/background/outro mixing produces a single MP3; in v0.8.x, background plays once at 25% of the requested gain, without looping (implicit attenuation removed at milestone 9.7). Lock, tokens and authorization remain shared; the native path returns execution outcomes described in section 3.

POST /v1/music accepts tempo, tracks and optional musical_animation. POST /v1/express accepts text, optional animation in seconds, optional music (tempo, tracks, placement, volume) and optional musical_animation in beats; at least animation or music is required. The two timelines are mutually exclusive. Beats are relative to the start of music, rounded to one tenth of a second; for outro the speech offset is measured. Ear limits and the 58-second active event window remain in effect. Nominal synchronization, no guarantee of physical precision. MCP exposes enki_play_music(composition, musical_animation) and extends enki_express. The SoundFont remains local and unversioned. No new permanent service or OAuth changes.

## Extension v0.8.0 — Presence

Historical acceptance: test counts and configuration at that milestone are not the v0.9.0 acceptance targets.

- GET /v1/live: local response without external I/O, used by the supervisor at startup.
- GET /v1/health: aggregate health, HTTP 200 even when degraded; Gateway, Enki, speech and music.
- GET /v1/state (Bearer): state, available, commands_enabled; enki_get_state is the seventh MCP tool.
- GET /v1/diagnostics (Bearer): version, NabWeb state, clients, ears, audio/RFID hardware presence and dependencies. No diagnostics exposed through MCP.
- Originally, primary state was obtained through NabBlockly GET /api/state. In the v0.9.0 reference configuration it comes from the native adapter; uncached NabWeb GET /system-info/ still corroborates it. Disagreement or unavailable source: unknown. Only HTML diagnostics may use the short cache.
- Fresh check under lock before generation and audio submission, or before silent animation: idle required. HTTP 409 for known non-idle state, 503 for unknown/unreachable/disabled, 429 when busy. No automatic wake-up, no automatic retry and no atomicity between state read and command. Direct calls to PyNab outside the Gateway bypass its governance; the firewall reduces this access.
- Nabclockd remains autonomous. Manual override is restricted to local administration; no sleep/wakeup endpoint; in v0.9.0 the application SSH key is restricted to the Native Adapter. Daily schedules switch at 03:00 in the installed version.
- Musicality: long resonance tails are truncated with a one-second fade if necessary, nominal budget +10 s and 70 s MP3 cap (frame margin at the absolute cap). No silence removal. Intermediate rendering remains bounded by the FluidSynth timeout.
- User validation on December 5, 2026: 92 unit tests, 128/128 instruments on a reference composition and audible fade validation; not proof of all possible compositions.
- NabBlockly exposes state, mode and command, not info. Native notifications are stored in Nabd memory and displayed only at idle; native port 10543 remains local. NabBlockly runs as root and its LAN HTTP is unauthenticated: pre-existing security debt.

## Extension v0.8.1 — Family Access

Historical acceptance: test counts and configuration at that milestone are not the v0.9.0 acceptance targets.

- ENKI_ALLOWED_SUBS: comma-separated Keycloak UUIDs; ENKI_ALLOWED_SUB remains supported in legacy mode. Configure exactly one nonempty parameter. Invalid or ambiguous list: startup refused. auth_config.py shares validation between supervisor and MCP server.
- Each JWT must still satisfy RS256 signature, issuer, audience, client, expiry, Bearer type, authorized UUID and enki:speak role. The returned subject is that of the validated JWT. No expansion of physical capabilities or public routes.
- Keycloak: offline session idle 90 days, max limited enabled, max 365 days, access token 5 minutes, rotation with maximum reuse 0. offline_access configured as Default scope on enki-chatgpt; verify offline sessions. Existing account persistence confirmed by the user, no one-year guarantee on the client side.
- To revoke: disable the account or remove the role and revoke its offline sessions in Keycloak; an already issued JWT may remain valid until expiry. Also remove its UUID from the allowlist and restart to refuse new invocations without waiting for expiry. Do not assume revocation interrupts an already submitted command.
- User validation: 94 unit tests, public startup with multiple UUIDs and OAuth persistence for the existing account. Mocked JWT tests cover two identities and rejection of an outsider or missing role. Actual second-identity acceptance and revocation tests remain outstanding (MCP installation unavailable on the tested free family account). The plugin has not been published or shared.

## Reliability — milestone 9.6

The restricted native adapter (`native/native_adapter.py`) runs on the rabbit through a dedicated SSH identity; `gateway/native_transport.py` invokes it with strict host-key checking, no agent or forwarding. This is distinct from administrator SSH. No PyNab modification is required.

For audio without choreography, `ENKI_NATIVE_VERIFIED_AUDIO=on` requires native audio and native state. The Gateway measures duration, computes size and SHA-256, and passes a restricted token to the adapter. The adapter checks idle state before downloading, enforces the configured HTTP origin, disallows redirects, bounds the file to 2 MiB, checks size and digest, then rechecks state before local playback. The private RAM spool `/dev/shm/enki-audio` has mode 0700 and files 0600. A common lock covers download and playback. Completed verified commands require explicit adapter integrity evidence; uncertain outcomes are retained temporarily and never retried or routed to streaming automatically. At milestone 9.6, audio with choreography remained on the historical path.

Acceptance on December 5, 2026: 217 unit tests (153 Gateway/MCP, 64 native), negative request rejected on hardware, short speech and full Rimbaud poem heard by the user, MCP completed with integrity evidence, RAM spool empty afterward. Native completion is not independent acoustic confirmation. Remaining limitations: stale spool cleanup after 600 seconds is triggered by subsequent verified requests, not periodic; the rabbit does not independently measure declared audio duration.

## Reliability — milestone 9.7

`ENKI_NATIVE_VERIFIED_EXPRESSION=on` requires verified audio and native animation. The Gateway sends the final MP3 size, SHA-256, measured playback duration, structured animation events and active animation duration through the restricted `verified_expression` SSH operation. The adapter independently validates and encodes the animation, rejects audio duration shorter than the timeline including the ear settling tail, downloads into the private RAM spool and verifies the digest, then submits a single native sequence item containing local audio and locally generated MTL. No raw MTL or caller-supplied path. Existing lock, idle checks, bounded transfer, cleanup and uncertain-outcome retention are shared with verified audio. No fallback on rejection or uncertainty. When the option is off, combined audio and choreography retain the historical transport.

The Gateway preserves the existing padding margin and music-relative timing, including the measured speech offset for outro. Mixing uses the explicit music gain (0.05–1) in all placements; background plays once. The historical 0.25 multiplier was removed after audible acceptance failed at effective gains 0.0875 and 0.25 and succeeded at 1.0. The final limiter remains in place. Gain is not perceived loudness or track normalization.

Acceptance on December 5–6, 2026: 71 native adapter tests, matching deployed SHA-256, two invalid expression requests rejected and subsequent idle query successful; 159 Gateway/MCP tests passed again after gain correction. User confirmed speech, instrumental music, background mix and music-relative outro with choreography; verified completion returned for each accepted scenario. RAM spool empty after final expression. The explicit-gain regression test subsequently passed. Remaining limitations from 9.6 (no independent acoustic confirmation or duration measurement by adapter, request-triggered stale cleanup) remain.

## Security acceptance — December 6, 2026 (milestone 9.10.1)

The reference configuration enables all seven native flags in `gateway/.env.example`. Legacy paths remain explicitly configurable, never an automatic fallback. PyNab remains autonomous and unmodified.

**Trust boundaries.** Public access is HTTPS over TCP 443 forwarded to Caddy 8443 on the Mac; Caddy exposes only the MCP endpoint, resource metadata and required Keycloak realm routes. HTTP/1.1 and HTTP/2 only; public Server header removed. Gateway 8000, MCP 8001, Keycloak 8081, Kokoro 8880 and PostgreSQL 5432 listen on loopback. LAN audio 8765 is restricted to the rabbit's source address and expiring random tokens. SSH uses a dedicated key, strict host checking and a root-controlled forced command; the adapter account has no password login, TTY or forwarding. Its authorized key is restricted to the Mac LAN address. The Pi firewall limits TCP 22 and 8080 to that Mac, TCP 80 to the local IPv4 subnet, blocks other unsolicited inbound TCP and forwarding, and preserves loopback, established traffic, DHCP and necessary ICMP. IPv6 has no inbound TCP exception. No Pi WAN forwarding was observed in the router configuration. Source-address restrictions are not cryptographic identity.

**Audio storage.** On the Mac, a private 0700 temporary directory and a 0600 ownership lock are created per Gateway instance. Successful verified audio is removed on completion; registered tokens expire after 600 seconds. Normal shutdown removes the current directory; the in-memory token registry is not restored after restart. Every 60 seconds the Gateway checks marked orphan directories: an unlocked, same-user, correctly permissioned directory with no recent entries (mtime/ctime at least 900 seconds old) can be removed. Symlinks and unexpected objects are excluded; unmarked historical directories are not automatically deleted. Cleanup requires a running Gateway and a functioning filesystem and clock. The Pi RAM spool has separate request-triggered cleanup after 600 seconds; it is not periodic. No automatic replay of uncertain commands.

**Evidence.** Static review was targeted, not exhaustive. Local permissions, listeners and effective SSH restrictions were inspected; firewall persistence and independent Pi reboot were verified. Speech, music and synchronized expression were physically confirmed after upgrading Python and rebooting the Pi. Twenty HTTP checks passed (15 denied routes 404, three discovery/JWKS routes 200, absent and invalid MCP tokens 401); a separate mobile-network check confirmed external access and denied routes. After Caddy hardening, tested responses preserved HTTP status and authentication metadata without Server or Alt-Svc. A simulated process exit produced an orphan spool that disappeared automatically while the active spool survived. The user confirmed 169 Gateway/MCP tests and 71 native adapter tests (240 cumulative), including the explicit-gain regression and nine spool tests.

**Residual risks and limits.** SEC-01: residual files may remain while the Gateway is stopped or cleanup cannot proceed; legacy unmarked spools require manual inspection. SEC-02: LAN audio HTTP integrity is verified but confidentiality is not provided. SEC-03: the Pi runs an obsolete Raspbian 10 Buster / Linux 5.10.103+ / Python 3.7.3 stack; the firewall reduces exposure, not software vulnerabilities. SEC-04: PyNab's unauthenticated web interface remains available on the trusted LAN. SEC-05: Buster package repositories were unavailable or failed signature validation; no insecure APT bypass or OS upgrade was performed. Router UPnP remains enabled for household equipment. No complete WAN port scan, PyNab audit, native/Java dependency CVE audit or Git history secret scan was performed. Python dependency scans returned no known vulnerabilities for covered packages; local/unindexed packages were excluded. Native completion is not independent physical confirmation; declared duration is not independently measured by the adapter. Actual DNS address change, certificate renewal and immediate revocation were not demonstrated by this audit.

## Final v0.9.0 acceptance

December 6, 2026: targeted resilience and operations review, HTTP 200 health check, dependency health check fix and associated regression test. 170 Gateway/MCP tests and 71 Native Adapter tests passed (241 total). Prior physical acceptance remains applicable. Not every failure scenario was reproduced on hardware.
