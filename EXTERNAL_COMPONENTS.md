# External component provenance / Provenance des composants externes

Reference installation for Enki v1.0.0: macOS on Apple Silicon, observed on December 6, 2026 before the release version update. These are identification and integrity records, not an installer and not proof that a fresh deployment has been qualified. Version v1.0.1 leaves the runtime dependency versions and native adapter unchanged.

Installation de référence pour Enki v1.0.0 : macOS sur Apple Silicon, constat du 6 décembre 2026 avant la mise à jour du numéro de version. Ces références identifient les composants et leurs empreintes ; elles ne constituent ni un installateur ni la qualification d'une installation neuve. La v1.0.1 ne modifie ni les versions des dépendances d'exécution ni l'adaptateur natif.

## Kokoro-FastAPI

- Upstream: [remsky/Kokoro-FastAPI](https://github.com/remsky/Kokoro-FastAPI).
- Exact source revision: [b59f648ba180460f7768c523d277d3c3c9c5a3a9](https://github.com/remsky/Kokoro-FastAPI/tree/b59f648ba180460f7768c523d277d3c3c9c5a3a9).
- Observed `git describe --tags --always`: `v0.8.0-rc1-172-gb59f648`. The source's [pyproject.toml](https://github.com/remsky/Kokoro-FastAPI/blob/b59f648ba180460f7768c523d277d3c3c9c5a3a9/pyproject.toml) declares version `0.10.1-rc1`; these are different version identifiers, not a contradiction.
- Local Git status: clean (does not establish the integrity of ignored model files or the virtual environment).
- [License at this revision](https://github.com/remsky/Kokoro-FastAPI/blob/b59f648ba180460f7768c523d277d3c3c9c5a3a9/LICENSE): Apache-2.0.
- Qualified runtime: Python 3.12.16; native Apple Silicon MPS, using the upstream `start-gpu_mac.sh` script.
- The upstream lockfile does not reproduce the previously qualified installed dependency set. The installed package inventory is recorded, and a fresh source checkout and virtual environment were successfully reconstructed on the reference Mac on December 6, 2026. Real synthesis using that reconstructed environment also passed on December 6, 2026. Do not silently substitute the upstream lockfile for that environment.

For a new checkout only, from the Enki repository root, the source can be retrieved at the reference revision:

```bash
git clone --no-checkout https://github.com/remsky/Kokoro-FastAPI.git Kokoro-FastAPI
git -C Kokoro-FastAPI checkout --detach b59f648ba180460f7768c523d277d3c3c9c5a3a9
```

This does not install dependencies or models. Do not run these commands against an existing installation. Cette commande récupère les sources uniquement, sans installer les dépendances ni les modèles ; ne pas l'utiliser sur une installation existante.

### Reference dependency inventory / Inventaire des dépendances de référence

The reference interpreter reported 135 metadata entries representing 134 distinct distribution names. The identical duplicate metadata entry for the editable `kokoro-fastapi==0.10.1rc1` project is collapsed in the normalized inventory. Key versions include torch 2.15.0, transformers 5.24.1, fastapi 0.165.0, starlette 1.10.0 and numpy 2.2.6.

- [Observed installed versions](requirements/kokoro-macos-arm64-py312-observed.txt) — 134 distinct names.
- [Fresh environment requirements](requirements/kokoro-macos-arm64-py312.txt) — 133 external distributions; the editable project is installed separately from the pinned source. The direct spaCy model wheel URL comes from the pinned upstream pyproject.toml.

This is a platform-specific observed version snapshot, not an artifact-hash lockfile. Package indexes, available wheels, build dependencies and the actual origin of installed artifacts have not been independently reproduced. Do not use it as a cross-platform environment specification.

For a **fresh** Kokoro checkout within an independent Enki source tree, with uv and the qualified Python installed, run from the Enki root (never against the running reference installation):

```bash
(
  set -e
  ROOT="$(pwd -P)"
  test "$(uname -s)" = Darwin
  test "$(uname -m)" = arm64
  test -f "$ROOT/requirements/kokoro-macos-arm64-py312.txt"
  test -f "$ROOT/scripts/check_kokoro_versions.py"
  cd "$ROOT/Kokoro-FastAPI"
  test "$(git rev-parse HEAD)" = b59f648ba180460f7768c523d277d3c3c9c5a3a9
  test -z "$(git status --porcelain --untracked-files=no)"
  if [ -e .venv ] || [ -L .venv ]; then
    echo "Existing Kokoro environment; refusing to replace it." >&2
    exit 1
  fi
  uv venv --managed-python --python 3.12.16 .venv
  uv pip sync --python .venv/bin/python "$ROOT/requirements/kokoro-macos-arm64-py312.txt"
  uv pip install --python .venv/bin/python --no-deps -e .
  uv pip check --python .venv/bin/python
  .venv/bin/python "$ROOT/scripts/check_kokoro_versions.py"
)
```

This recipe was executed successfully on a fresh checkout on December 6, 2026: 133 external distributions installed, editable Kokoro installed, uv pip check passed, and all 134 distinct installed versions matched the inventory. The same Mac and its existing uv cache were used. This is not a clean-machine test, nor a hash-pinned supply-chain reproduction. The installer reported that spaCy 3.8.5 was yanked for incorrectly specified Python 3.13 support; the reference stays on Python 3.12.16 and the observed version is deliberately retained rather than silently upgraded. It must not be used to replace an existing environment. Provision the model assets separately from the pinned sources, verify their digests, then qualify actual synthesis. The upstream startup script executes `uv pip install -e .` before starting Kokoro; check the version inventory again after startup to detect dependency drift. Do not run `uv sync` using the upstream Kokoro lockfile to recreate this reference set.

L'inventaire versionné contient 134 distributions distinctes ; le fichier d'installation contient les 133 dépendances externes. Le projet Kokoro est installé séparément en mode éditable. La recette ci-dessus est réservée à un nouvel environnement macOS arm64/Python 3.12.16. Elle a été exécutée avec succès le 6 décembre 2026 sur le Mac de référence (nouveau clone et nouvel environnement, cache uv existant) : 134 versions conformes et contrôle de compatibilité réussi. spaCy 3.8.5 est signalé comme retiré de la sélection normale pour une déclaration incorrecte de compatibilité Python 3.13 ; la version observée est conservée sur Python 3.12.16. Il ne s'agit pas d'une qualification sur machine vierge. Elle ne verrouille pas les empreintes des artefacts. Après préparation et démarrage, contrôler à nouveau les versions et vérifier les ressources vocales. Ne jamais synchroniser aveuglément le lockfile amont ni modifier l'environnement de production.

## Speech assets / Ressources vocales

The pinned upstream [download_model.py](https://github.com/remsky/Kokoro-FastAPI/blob/b59f648ba180460f7768c523d277d3c3c9c5a3a9/docker/scripts/download_model.py) fetches the v1.0 model from [Kokoro-82M revision 41e5892](https://huggingface.co/hexgrad/Kokoro-82M/tree/41e5892b9d8b43e56fc560f892312a328a410973), with a GitHub release fallback. New downloads are validated against the following expected SHA-256 values:

| Relative path in Kokoro-FastAPI | Expected SHA-256 (upstream) |
|---|---|
| `api/src/models/v1_0/kokoro-v1_0.pth` | `496dba118d1a58f5f3db2efc88dbdc216e0483fc89fe6e47ee1f2c53f18ad1e4` |
| `api/src/models/v1_0/config.json` | `5abb01e2403b072bf03d04fde160443e209d7a0dad49a423be15196b9b43c17f` |

For existing files, that downloader checks presence, minimum model size and JSON readability, but does not recompute the expected SHA-256. The Inno tuner downloader also skips already present weights. Do not treat successful startup as model integrity verification.

Pour les fichiers déjà présents, le script ne recalcule pas les SHA-256 attendus. Le téléchargement du tuner Inno ignore également les poids existants. Un démarrage réussi ne prouve donc pas l'intégrité des modèles.

Default French voice: `ff_siwis`. The upstream tree at the exact source revision identifies `api/src/voices/v1_0/ff_siwis.pt` as Git blob `5910d6a296f1e4713b426b18b3625ac4481bd952` (523425 bytes). On December 6, 2026, the reference installation returned the same Git blob ID. The local model and configuration SHA-256 values also matched both upstream digests in the table. Voice packs and tuner weights are not redistributed by Enki.

### Real synthesis check / Contrôle de synthèse réelle

Use only the independent checkout and its reconstructed environment. The upstream download function can provision the main model without invoking the optional tuner download:

```bash
cd Kokoro-FastAPI
.venv/bin/python -c 'import socket; socket.setdefaulttimeout(30); from docker.scripts.download_model import download_model; download_model("api/src/models/v1_0")'
cd ..
Kokoro-FastAPI/.venv/bin/python scripts/check_kokoro_synthesis.py
```

The check verifies the reference source, interpreter, model SHA-256 values and reference voice Git blob before loading the real model on MPS. It runs the ASGI application lifespan and requests the same MP3 speech endpoint used by Enki, then decodes and checks that audio is finite, non-silent and has a plausible duration. No listener or physical command is involved. It sets Hugging Face offline mode, but this is not a network sandbox; existing user caches may be used. The optional voice-cloning tuner is disabled. The smoke check is separate from the 254 hardware-independent tests.

Le contrôle utilise uniquement le clone indépendant. Il vérifie les empreintes, charge le vrai modèle MPS et décode une réponse MP3 de l'API en mémoire, sans ouvrir de port ni solliciter le lapin. Les caches locaux peuvent être utilisés ; le mode Hugging Face hors ligne ne constitue pas un confinement réseau. Le tuner facultatif reste désactivé. Ce contrôle est distinct des 254 tests automatisés.

### Observed synthesis result / Résultat de synthèse observé

December 6, 2026, independent source checkout and virtual environment on the reference Apple Silicon Mac. The main model and configuration were downloaded from the pinned Hugging Face revision, and both SHA-256 digests and the French voice Git blob matched before model loading.

| Check | Result |
|---|---|
| Model/configuration SHA-256 and voice Git blob | All matched |
| Model backend | Logs show model loaded and moved to MPS, with CPU fallback for unsupported operations |
| API response | HTTP 200, audio/mpeg |
| MP3 size | 58,028 bytes |
| Decoded audio duration | 3.62 seconds |
| Sample rate | 24,000 Hz |
| Audio check | Finite, non-silent audio |
| Physical commands | None submitted |

The pinned upstream model manager misleadingly reported cuda in its startup banner while the backend logs showed MPS and CUDA availability was false. PyTorch also emitted non-blocking warnings. The observed result is successful in-process ASGI speech generation, not independent confirmation of pronunciation or audible playback. It does not qualify the actual supervisor startup, a fresh OS, network isolation, or the complete Enki deployment.

Le 6 décembre 2026, la synthèse française a réussi dans le clone indépendant : modèle et voix vérifiés, réponse HTTP 200, MP3 non silencieux de 58 028 octets, durée 3,62 s et fréquence 24 kHz. Les traces du moteur indiquent MPS avec repli CPU, malgré une mention cuda incohérente du gestionnaire et CUDA indisponible. Aucun port ouvert par le test, aucune commande physique ; pas de validation auditive indépendante. Le démarrage réel via le superviseur, une machine vierge et le déploiement Enki complet restent hors du périmètre de cette recette.

### Actual supervisor startup / Démarrage réel via le superviseur

On December 6, 2026, the independent Enki source tree was started on the reference infrastructure with `bash start.sh --public`. All six expected processes were running; the optional DNS Updater was absent. The local Gateway health endpoint returned status ok for gateway, enki, speech and music. The reconstructed Kokoro environment still matched all 134 distribution versions after the actual startup script ran. The existing remote MCP connection returned idle, available true and commands_enabled true via a read-only state request. No physical command was submitted in this check. Subsequent remote MCP commands for speech, original instrumental music and speech with synchronized original musical outro all returned verified native completion, and the user confirmed physical playback and choreography. Existing Keycloak, PostgreSQL, domain, certificate infrastructure, Pi and native adapter were reused; post-playback RAM spool inspection and 19 HTTPS checks from the Mac passed, and four browser checks on an external mobile network were user-confirmed. This does not establish clean-machine installation or a complete external exposure assessment.

Le 6 décembre 2026, le dépôt indépendant a démarré sur l'infrastructure de référence en mode `--public` : six processus actifs, absence du DNS Updater, quatre composants en bonne santé et 134 versions Kokoro toujours conformes. La connexion MCP distante existante a retourné un état idle, disponible et commandes activées, sans commande physique. Les commandes MCP distantes ultérieures de parole, musique instrumentale originale et parole suivie d'un final musical synchronisé ont toutes retourné un achèvement natif vérifié ; l'utilisateur a confirmé la restitution physique et la chorégraphie. L'infrastructure OAuth/HTTPS et le Pi existants sont réutilisés ; le répertoire RAM était vide, les 19 contrôles HTTPS depuis le Mac ont réussi et quatre contrôles via navigateur sur réseau mobile externe ont été confirmés par l'utilisateur. Cette recette ne démontre ni l'installation sur machines vierges ni un audit exhaustif d'exposition.

## Raspberry Pi firmware and legacy transport / Micrologiciel et transport historique

Reference PyNab installation observed on December 6, 2026:

- Upstream [nabaztag2018/pynab](https://github.com/nabaztag2018/pynab).
- Version [v1.0.2](https://github.com/nabaztag2018/pynab/tree/v1.0.2), exact commit `6a847d66f35daada99f995881b199d7ff7ffd911`. The upstream tag resolves to that commit, and the local Git checkout reported no changes.
- [License at this revision](https://github.com/nabaztag2018/pynab/blob/6a847d66f35daada99f995881b199d7ff7ffd911/LICENSE): GNU GPL v3.
- Enki uses the existing Nabd and NabWeb interfaces; the Native Adapter is a separate process and does not import PyNab modules. Do not reinstall or downgrade working firmware solely to match this historical reference.
- NabBlockly is installed as a separate clean Git checkout inside PyNab. The local revision matches upstream [v1.0.3](https://github.com/pguyot/nabblockly/tree/v1.0.3), commit `763756d15909f149ad36405865ea068fd04748f5`. No general project license was found in the local search or the complete upstream Git tree; the [Erlang application metadata](https://github.com/pguyot/nabblockly/blob/763756d15909f149ad36405865ea068fd04748f5/apps/nabblockly/src/nabblockly.app.src) declares `{licenses, []}`. Some bundled third-party material has its own notices. Do not infer redistribution permission for the overall project. NabBlockly is not redistributed and is not required for the recommended native transport.

Le 6 décembre 2026, le dépôt local PyNab était propre et son commit correspondait exactement au tag officiel v1.0.2. NabBlockly est présent à part dans l'installation, mais absent de l'arborescence Git amont de cette version. Le clone séparé est propre et correspond au tag amont v1.0.3, commit `763756d15909f149ad36405865ea068fd04748f5`. Aucune licence générale n'a été identifiée dans l'arborescence amont ou la recherche locale ; les métadonnées Erlang déclarent `{licenses, []}`. Ne pas présumer un droit de redistribution. Enki ne redistribue pas PyNab ni NabBlockly ; le transport natif est la configuration de référence. Ne pas réinstaller ou rétrograder un micrologiciel fonctionnel uniquement pour reproduire cette référence historique.

## Musical assets / Ressources musicales

| Property | Reference observation |
|---|---|
| File | `music/soundfonts/FluidR3_GM.sf2` |
| Size | Approximately 142 MiB (as reported by `ls -lh`) |
| SHA-256 | `74594e8f4250680adf590507a306655a299935343583256f3b722c48a1bc1cb0` |
| Accompanying license | `music/soundfonts/FluidR3_LICENSE.txt` present |
| Accompanying license verified | MIT for the SoundFont (Frank Wen, 2000–2002, 2008); Debian packaging copyright Toby Smithe (2008), GPL-2.0-or-later |
| Exact acquisition artifact | Not independently established; the accompanying notice identifies the Debianized Fluid package and its historical MuseScore upstream source |

This is the observed digest of the installed SoundFont, not a publisher-provided checksum or independent authenticity proof. The actual accompanying license text was inspected and confirms MIT for the SoundFont itself; it distinguishes Debian packaging under GPL-2.0-or-later. Obtain the SoundFont and its original license separately; neither file is imported into Enki's source repository.

Cette empreinte est celle du fichier installé, et non une empreinte publiée par un éditeur ou une preuve indépendante d'authenticité. La banque de sons et sa licence sont à récupérer séparément.

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for the licensing boundary and [STARTUP.md](STARTUP.md) / [STARTUP_FR.md](STARTUP_FR.md) for operations.
