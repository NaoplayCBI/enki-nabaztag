# External component provenance / Provenance des composants externes

Reference installation: macOS on Apple Silicon, Enki v0.9.0, observed on December 6, 2026. These are identification and integrity records, not an installer and not proof that a fresh deployment has been qualified.

Installation de référence : macOS sur Apple Silicon, Enki v0.9.0, constat du 6 décembre 2026. Ces références identifient les composants et leurs empreintes ; elles ne constituent ni un installateur ni la qualification d'une installation neuve.

## Kokoro-FastAPI

- Upstream: [remsky/Kokoro-FastAPI](https://github.com/remsky/Kokoro-FastAPI).
- Exact source revision: [b59f648ba180460f7768c523d277d3c3c9c5a3a9](https://github.com/remsky/Kokoro-FastAPI/tree/b59f648ba180460f7768c523d277d3c3c9c5a3a9).
- Observed `git describe --tags --always`: `v0.8.0-rc1-172-gb59f648`. The source's [pyproject.toml](https://github.com/remsky/Kokoro-FastAPI/blob/b59f648ba180460f7768c523d277d3c3c9c5a3a9/pyproject.toml) declares version `0.10.1-rc1`; these are different version identifiers, not a contradiction.
- Local Git status: clean (does not establish the integrity of ignored model files or the virtual environment).
- [License at this revision](https://github.com/remsky/Kokoro-FastAPI/blob/b59f648ba180460f7768c523d277d3c3c9c5a3a9/LICENSE): Apache-2.0.
- Qualified runtime: Python 3.12.16; native Apple Silicon MPS, using the upstream `start-gpu_mac.sh` script.
- The upstream lockfile does not reproduce the previously qualified installed dependency set. The installed package inventory is now recorded; a fresh reconstruction still requires qualification. Do not silently substitute the upstream lockfile for that environment.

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

This recipe has not yet been executed on a fresh checkout. It must not be used to replace an existing environment. Provision the model assets separately from the pinned sources, verify their digests, then qualify actual synthesis. The upstream startup script executes `uv pip install -e .` before starting Kokoro; check the version inventory again after startup to detect dependency drift. Do not run `uv sync` using the upstream Kokoro lockfile to recreate this reference set.

L'inventaire versionné contient 134 distributions distinctes ; le fichier d'installation contient les 133 dépendances externes. Le projet Kokoro est installé séparément en mode éditable. La recette ci-dessus est réservée à un nouvel environnement macOS arm64/Python 3.12.16 et reste à qualifier. Elle ne verrouille pas les empreintes des artefacts. Après préparation et démarrage, contrôler à nouveau les versions et vérifier les ressources vocales. Ne jamais synchroniser aveuglément le lockfile amont ni modifier l'environnement de production.

## Speech assets / Ressources vocales

The pinned upstream [download_model.py](https://github.com/remsky/Kokoro-FastAPI/blob/b59f648ba180460f7768c523d277d3c3c9c5a3a9/docker/scripts/download_model.py) fetches the v1.0 model from [Kokoro-82M revision 41e5892](https://huggingface.co/hexgrad/Kokoro-82M/tree/41e5892b9d8b43e56fc560f892312a328a410973), with a GitHub release fallback. New downloads are validated against the following expected SHA-256 values:

| Relative path in Kokoro-FastAPI | Expected SHA-256 (upstream) |
|---|---|
| `api/src/models/v1_0/kokoro-v1_0.pth` | `496dba118d1a58f5f3db2efc88dbdc216e0483fc89fe6e47ee1f2c53f18ad1e4` |
| `api/src/models/v1_0/config.json` | `5abb01e2403b072bf03d04fde160443e209d7a0dad49a423be15196b9b43c17f` |

For existing files, that downloader checks presence, minimum model size and JSON readability, but does not recompute the expected SHA-256. The Inno tuner downloader also skips already present weights. Do not treat successful startup as model integrity verification.

Pour les fichiers déjà présents, le script ne recalcule pas les SHA-256 attendus. Le téléchargement du tuner Inno ignore également les poids existants. Un démarrage réussi ne prouve donc pas l'intégrité des modèles.

Default French voice: `ff_siwis`. The upstream tree at the exact source revision identifies `api/src/voices/v1_0/ff_siwis.pt` as Git blob `5910d6a296f1e4713b426b18b3625ac4481bd952` (523425 bytes). On December 6, 2026, the reference installation returned the same Git blob ID. The local model and configuration SHA-256 values also matched both upstream digests in the table. Voice packs and tuner weights are not redistributed by Enki.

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
