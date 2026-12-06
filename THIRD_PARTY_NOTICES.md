# Third-party components and attribution / Composants tiers et attribution

Enki project source is licensed under Apache-2.0 (see [LICENSE](LICENSE) and [NOTICE](NOTICE)). This repository distributes Enki source, tests and documentation, not the binaries, model weights, voice packs, SoundFonts, operating systems or complete source trees of the external products below. Install those separately from trusted sources, and retain their original license and copyright notices. Their licenses are not replaced by Enki's license.

Le dépôt distribue les sources d'Enki, ses tests et sa documentation, et non les binaires, modèles, voix, banques de sons, systèmes d'exploitation ou dépôts complets des composants externes. Installer ces composants séparément, depuis des sources de confiance, en conservant leurs licences et mentions d'origine.

## Runtime components / Composants d'exécution

| Component | Upstream license or status | Use by Enki |
|---|---|---|
| [PyNab](https://github.com/nabaztag2018/pynab) | [GNU GPL v3 at v1.0.2](https://github.com/nabaztag2018/pynab/blob/6a847d66f35daada99f995881b199d7ff7ffd911/LICENSE); see upstream file notices for exact terms | Existing firmware/services; Nabd JSON protocol and NabWeb HTTP. No PyNab module imported by the native adapter. |
| [NabBlockly v1.0.3](https://github.com/pguyot/nabblockly/tree/v1.0.3) | No general project license identified at commit `763756d15909f149ad36405865ea068fd04748f5`; upstream tree has no general LICENSE/COPYING file and application metadata lists no licenses. Do not assume redistribution rights | Optional historical HTTP transport, not bundled or required for native audio/control. |
| [Kokoro-FastAPI](https://github.com/remsky/Kokoro-FastAPI) | [Apache-2.0 at the reference revision](https://github.com/remsky/Kokoro-FastAPI/blob/b59f648ba180460f7768c523d277d3c3c9c5a3a9/LICENSE); the [README at the same revision](https://github.com/remsky/Kokoro-FastAPI/blob/b59f648ba180460f7768c523d277d3c3c9c5a3a9/README.md#license) identifies inference code adapted from StyleTTS2 as MIT-licensed | Separate local HTTP speech synthesis service. |
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) | Apache-2.0 for upstream model weights; consult model/voice attribution and individual asset notices | Speech model installed separately. Other locally installed models and voice assets require their own provenance checks. |
| [FluidSynth](https://www.fluidsynth.org/wiki/LicensingFAQ/) | LGPL; exact binary obligations depend on build and linked libraries | Separate command-line MIDI renderer. |
| [FluidR3 GM](https://github.com/pianobooster/fluid-soundfont) | MIT, confirmed in the installed accompanying license, copyright Frank Wen (2000–2002, 2008); Debian packaging copyright Toby Smithe (2008), GPL-2.0-or-later. See [upstream MIT notice](https://github.com/pianobooster/fluid-soundfont/blob/main/COPYING) | External SoundFont; retain the license accompanying the actual file. |
| [FFmpeg / FFprobe](https://www.ffmpeg.org/legal.html) | LGPL-2.1-or-later by default, GPL-2.0-or-later when applicable build options are enabled; actual build may have other restrictions | Separate audio processing executables. |
| [Caddy](https://github.com/caddyserver/caddy/blob/master/LICENSE) | Apache-2.0 | Separate optional HTTPS reverse proxy. |
| [Keycloak](https://github.com/keycloak/keycloak/blob/main/LICENSE.txt) | Apache-2.0 | Separate optional OAuth identity service. |
| [PostgreSQL](https://www.postgresql.org/about/licence/) | PostgreSQL License | Separate optional database. |
| [OpenJDK](https://github.com/openjdk/jdk/blob/master/LICENSE) | GPL v2; Classpath Exception applies where indicated by the relevant notices | Runtime for Keycloak; installed separately. |
| [uv](https://docs.astral.sh/uv/reference/policies/license/) | MIT OR Apache-2.0 | Environment and dependency management. |
| [CPython](https://docs.python.org/3/license.html) | PSF license and accompanying third-party notices | Runtime; installed separately. |

The Gateway's Python dependencies are declared in [gateway/pyproject.toml](gateway/pyproject.toml) and pinned in [gateway/uv.lock](gateway/uv.lock). Those files are a dependency inventory, not a complete license manifest. The installed distributions' license metadata and notices must be checked before bundling any dependencies. The GitHub Actions workflow uses separately distributed tools; it does not redistribute them.

## Scope of the review / Périmètre de la revue

Upstream project licenses were reviewed on December 6, 2026. This is a preliminary source-distribution inventory, not an exhaustive audit of every transitive dependency, binary build, model, voice asset or installed version. The exact Kokoro source revision and observed SoundFont digest are now recorded in [EXTERNAL_COMPONENTS.md](EXTERNAL_COMPONENTS.md). The installed Kokoro version inventory, main model/configuration and reference voice integrity, and accompanying SoundFont license are recorded there. Fresh source and Python environment reconstruction succeeded on the reference Mac. Real French MP3 synthesis in that environment also passed after downloading and verifying the pinned model assets. Complete artifact provenance (including the exact SoundFont acquisition artifact and other speech assets) still requires confirmation. The installed PyNab and NabBlockly revisions match the official v1.0.2 and v1.0.3 tags respectively, and are recorded in EXTERNAL_COMPONENTS.md. NabBlockly's general license remains unidentified; its code is not redistributed. The Native Adapter is a separate process communicating with Nabd over its local protocol; Enki neither distributes nor modifies PyNab. This separation is relevant to licensing but is not a blanket legal determination for future combined distributions. Reassess licensing before shipping a bundled image, binary distribution or copied upstream code.

La revue concerne la distribution des sources. Les licences et versions exactes des composants effectivement installés, ainsi que l'origine des modèles et banques de sons, restent à rapprocher de cet inventaire. Toute distribution combinée ou reprise de code tiers nécessite une nouvelle analyse.

Nabaztag and TagTagTag are names of the respective external projects/products. Enki is an independent project; its name and documentation do not imply endorsement or official affiliation.
