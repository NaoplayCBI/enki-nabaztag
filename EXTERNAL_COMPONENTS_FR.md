# Provenance des composants externes

[English](EXTERNAL_COMPONENTS.md) | [Français](EXTERNAL_COMPONENTS_FR.md)

Installation de référence pour Enki v1.0.0 sous macOS sur Apple Silicon, observée le 6 décembre 2026 avant la mise à jour du numéro de version. Ce relevé identifie les composants et documente leur intégrité. Il ne fournit pas d’installateur et ne qualifie pas un déploiement neuf. La v1.0.1 conserve les versions des dépendances d’exécution et l’adaptateur natif.

## Kokoro-FastAPI

- Dépôt amont : [remsky/Kokoro-FastAPI](https://github.com/remsky/Kokoro-FastAPI).
- Révision exacte des sources : [b59f648ba180460f7768c523d277d3c3c9c5a3a9](https://github.com/remsky/Kokoro-FastAPI/tree/b59f648ba180460f7768c523d277d3c3c9c5a3a9).
- Résultat observé de `git describe --tags --always` : `v0.8.0-rc1-172-gb59f648`. Le [pyproject.toml des sources](https://github.com/remsky/Kokoro-FastAPI/blob/b59f648ba180460f7768c523d277d3c3c9c5a3a9/pyproject.toml) déclare `0.10.1-rc1`. Les deux identifiants suivent des conventions différentes.
- État Git local propre. Ce contrôle ne couvre pas les fichiers de modèles ignorés par Git ni l’environnement virtuel.
- [Licence à cette révision](https://github.com/remsky/Kokoro-FastAPI/blob/b59f648ba180460f7768c523d277d3c3c9c5a3a9/LICENSE) : Apache-2.0.
- Environnement d’exécution qualifié : Python 3.12.16 et MPS natif sur Apple Silicon, avec le script amont `start-gpu_mac.sh`.
- Le lockfile amont ne reproduit pas l’ensemble de dépendances installées précédemment qualifié. L’inventaire des paquets installés est consigné. Un nouveau clone et un nouvel environnement virtuel ont été reconstruits sur le Mac de référence le 6 décembre 2026. La synthèse réelle a réussi le même jour dans cet environnement. Utiliser l’inventaire de référence pour reproduire cet environnement.

Depuis la racine du dépôt Enki, récupérer les sources à la révision de référence dans un nouveau clone.

```bash
git clone --no-checkout https://github.com/remsky/Kokoro-FastAPI.git Kokoro-FastAPI
git -C Kokoro-FastAPI checkout --detach b59f648ba180460f7768c523d277d3c3c9c5a3a9
```

Ces commandes récupèrent uniquement les sources. Elles n’installent ni les dépendances ni les modèles. Les réserver aux nouveaux clones.

### Inventaire des dépendances de référence

L’interpréteur de référence a signalé 135 entrées de métadonnées correspondant à 134 noms de distributions distincts. L’inventaire normalisé regroupe les deux entrées identiques du projet éditable `kokoro-fastapi==0.10.1rc1`. Les versions principales comprennent torch 2.15.0, transformers 5.24.1, fastapi 0.165.0, starlette 1.10.0 et numpy 2.2.6.

- [Versions installées observées](requirements/kokoro-macos-arm64-py312-observed.txt) — 134 noms distincts.
- [Dépendances pour un nouvel environnement](requirements/kokoro-macos-arm64-py312.txt) — 133 distributions externes. Le projet éditable s’installe séparément à partir des sources épinglées. L’URL directe du paquet wheel du modèle spaCy provient du fichier pyproject.toml amont à cette révision.

Ce relevé de versions est propre à la plateforme et ne verrouille pas les empreintes des artefacts. Les index de paquets, les wheels disponibles, les dépendances de compilation et l’origine effective des artefacts installés n’ont pas été reproduits indépendamment. Réserver ce relevé à la plateforme de référence.

Avec uv et la version qualifiée de Python, exécuter les commandes depuis la racine d’un clone indépendant d’Enki contenant un nouveau clone de Kokoro. Réserver cette procédure aux nouveaux environnements.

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

La procédure a réussi le 6 décembre 2026 sur un nouveau clone. Les 133 distributions externes et le projet Kokoro en mode éditable ont été installés, `uv pip check` a réussi et les 134 versions distinctes installées correspondaient à l’inventaire. Le test réutilisait le Mac de référence et son cache uv. Il ne qualifie pas une machine vierge ni une reconstruction avec des empreintes d’artefacts épinglées. L’installateur a signalé le retrait de spaCy 3.8.5 de la sélection normale en raison d’une déclaration erronée de compatibilité avec Python 3.13. La référence conserve Python 3.12.16 et la version observée de spaCy. Réserver la procédure aux nouveaux environnements. Installer séparément les ressources des modèles à partir des sources épinglées, vérifier leurs empreintes, puis contrôler la synthèse réelle. Le script de démarrage amont exécute `uv pip install -e .` avant de lancer Kokoro. Comparer à nouveau les versions après le démarrage pour repérer toute dérive. Éviter `uv sync` avec le lockfile amont de Kokoro pour recréer cet environnement de référence.

## Ressources vocales

Le script amont [download_model.py](https://github.com/remsky/Kokoro-FastAPI/blob/b59f648ba180460f7768c523d277d3c3c9c5a3a9/docker/scripts/download_model.py) épinglé récupère le modèle v1.0 depuis [Kokoro-82M à la révision 41e5892](https://huggingface.co/hexgrad/Kokoro-82M/tree/41e5892b9d8b43e56fc560f892312a328a410973), avec un repli vers une release GitHub. Les nouveaux téléchargements sont vérifiés avec les empreintes SHA-256 attendues ci-dessous.

| Chemin relatif dans Kokoro-FastAPI | SHA-256 attendu (amont) |
|---|---|
| `api/src/models/v1_0/kokoro-v1_0.pth` | `496dba118d1a58f5f3db2efc88dbdc216e0483fc89fe6e47ee1f2c53f18ad1e4` |
| `api/src/models/v1_0/config.json` | `5abb01e2403b072bf03d04fde160443e209d7a0dad49a423be15196b9b43c17f` |

Pour les fichiers déjà présents, le script vérifie leur présence, la taille minimale du modèle et la lisibilité du JSON, sans recalculer les SHA-256 attendus. Le script de téléchargement du tuner Inno ignore également les poids existants. Un démarrage réussi ne vérifie donc pas l’intégrité du modèle.

La voix française par défaut est `ff_siwis`. À la révision exacte des sources, l’arborescence amont identifie `api/src/voices/v1_0/ff_siwis.pt` comme l’objet Git de contenu `5910d6a296f1e4713b426b18b3625ac4481bd952` (523 425 octets). Le 6 décembre 2026, l’installation de référence a renvoyé le même identifiant. Les SHA-256 du modèle local et de sa configuration correspondaient également aux deux empreintes du tableau. Enki ne redistribue ni les fichiers de voix ni les poids du tuner.

### Contrôle de synthèse réelle

Utiliser uniquement le clone indépendant et son environnement reconstruit. La fonction de téléchargement amont permet de récupérer le modèle principal sans télécharger le tuner facultatif.

```bash
cd Kokoro-FastAPI
.venv/bin/python -c 'import socket; socket.setdefaulttimeout(30); from docker.scripts.download_model import download_model; download_model("api/src/models/v1_0")'
cd ..
Kokoro-FastAPI/.venv/bin/python scripts/check_kokoro_synthesis.py
```

Le contrôle vérifie les sources de référence, l’interpréteur, les SHA-256 des fichiers du modèle et l’identifiant Git de la voix de référence avant de charger le modèle réel sur MPS. Il exécute le cycle de vie de l’application ASGI, appelle la même route de synthèse MP3 qu’Enki et décode l’audio pour vérifier que le signal est fini, non silencieux et d’une durée plausible. Il n’ouvre aucun port et n’envoie aucune commande physique. Hugging Face est configuré en mode hors ligne, sans confinement réseau. Les caches utilisateur existants peuvent être utilisés. Le tuner facultatif de clonage vocal est désactivé. Ce contrôle est distinct des 254 tests indépendants du matériel.

### Résultat de synthèse observé

Le 6 décembre 2026, le contrôle a été effectué avec un clone indépendant et un environnement virtuel sur le Mac Apple Silicon de référence. Le modèle principal et sa configuration ont été téléchargés depuis la révision Hugging Face épinglée. Les deux SHA-256 et l’identifiant Git de la voix française correspondaient aux références avant le chargement du modèle.

| Contrôle | Résultat |
|---|---|
| SHA-256 du modèle et de la configuration, et identifiant Git de la voix | Tous conformes |
| Moteur du modèle | Les journaux indiquent un chargement sur MPS, avec repli CPU pour les opérations non prises en charge |
| Réponse de l’API | HTTP 200, audio/mpeg |
| Taille du MP3 | 58 028 octets |
| Durée de l’audio décodé | 3,62 secondes |
| Fréquence d’échantillonnage | 24 000 Hz |
| Contrôle audio | Signal fini et non silencieux |
| Commandes physiques | Aucune envoyée |

La bannière de démarrage du gestionnaire de modèles amont indiquait `cuda`, alors que les journaux du moteur indiquaient MPS et que CUDA était indisponible. PyTorch a également émis des avertissements non bloquants. Le contrôle a validé la génération vocale ASGI dans le processus. La prononciation et la restitution audible n’ont pas été vérifiées indépendamment. Le contrôle ne qualifie ni le démarrage réel via le superviseur, ni une installation sur un système vierge, ni l’isolation réseau, ni le déploiement complet d’Enki.

### Démarrage réel via le superviseur

Le 6 décembre 2026, le dépôt Enki indépendant a démarré sur l’infrastructure de référence avec `bash start.sh --public`. Les six processus attendus étaient actifs et le DNS Updater facultatif était absent. La route locale de contrôle de la Gateway a renvoyé l’état `ok` pour gateway, enki, speech et music. Les 134 versions de l’environnement Kokoro reconstruit étaient toujours conformes après l’exécution du script réel de démarrage. Sur la connexion MCP distante existante, une requête d’état en lecture seule a renvoyé `idle`, `available=true` et `commands_enabled=true`. Ce contrôle n’a envoyé aucune commande physique. Les commandes MCP distantes ultérieures de parole, de musique instrumentale originale et de parole suivie d’un final musical original synchronisé ont toutes renvoyé un achèvement natif vérifié. L’utilisateur a confirmé la restitution physique et la chorégraphie. Keycloak, PostgreSQL, le domaine, l’infrastructure de certificats, le Pi et l’adaptateur natif existants ont été réutilisés. Le contrôle du répertoire temporaire en RAM après lecture et les 19 contrôles HTTPS depuis le Mac ont réussi. L’utilisateur a confirmé quatre contrôles supplémentaires depuis un navigateur sur un réseau mobile externe. Cette recette ne qualifie pas l’installation sur machines vierges et ne couvre pas toute l’exposition externe.

## Micrologiciel du Raspberry Pi et transport historique

Installation PyNab de référence observée le 6 décembre 2026.

- Dépôt amont : [nabaztag2018/pynab](https://github.com/nabaztag2018/pynab).
- Version [v1.0.2](https://github.com/nabaztag2018/pynab/tree/v1.0.2), commit exact `6a847d66f35daada99f995881b199d7ff7ffd911`. Le tag amont correspond à ce commit et le clone Git local était propre.
- [Licence à cette révision](https://github.com/nabaztag2018/pynab/blob/6a847d66f35daada99f995881b199d7ff7ffd911/LICENSE) : GNU GPL v3.
- Enki utilise les interfaces existantes Nabd et NabWeb. L’adaptateur natif s’exécute dans un processus distinct et n’importe aucun module PyNab. Conserver un micrologiciel fonctionnel, même s’il diffère de cette référence historique.
- NabBlockly est installé dans PyNab sous forme de clone Git distinct et propre. La révision locale correspond au tag amont [v1.0.3](https://github.com/pguyot/nabblockly/tree/v1.0.3), au commit `763756d15909f149ad36405865ea068fd04748f5`. Aucune licence générale n’a été identifiée dans la recherche locale ni dans l’arborescence Git amont complète. Les [métadonnées de l’application Erlang](https://github.com/pguyot/nabblockly/blob/763756d15909f149ad36405865ea068fd04748f5/apps/nabblockly/src/nabblockly.app.src) déclarent `{licenses, []}`. Certains composants tiers fournis ont leurs propres mentions. Ne pas présumer d’un droit de redistribution pour l’ensemble du projet. Enki ne redistribue pas NabBlockly. Le transport natif recommandé fonctionne sans lui.

## Ressources musicales

| Propriété | Observation de référence |
|---|---|
| Fichier | `music/soundfonts/FluidR3_GM.sf2` |
| Taille | Environ 142 Mio (selon `ls -lh`) |
| SHA-256 | `74594e8f4250680adf590507a306655a299935343583256f3b722c48a1bc1cb0` |
| Licence fournie | Fichier `music/soundfonts/FluidR3_LICENSE.txt` présent |
| Licence fournie vérifiée | MIT pour le SoundFont (Frank Wen, 2000–2002, 2008). Empaquetage Debian sous GPL-2.0-or-later, copyright Toby Smithe (2008) |
| Artefact exact d’origine | Origine non établie indépendamment. La notice fournie identifie le paquet Fluid adapté à Debian et sa source amont historique chez MuseScore |

L’empreinte est celle du fichier installé. Elle n’est pas publiée par l’éditeur et ne prouve pas indépendamment son authenticité. La licence effectivement fournie a été examinée et confirme la licence MIT du SoundFont lui-même ainsi que la licence GPL-2.0-or-later de l’empaquetage Debian. Récupérer le SoundFont et sa licence d’origine séparément. Le dépôt de sources d’Enki ne contient aucun de ces deux fichiers.

Consulter [THIRD_PARTY_NOTICES_FR.md](THIRD_PARTY_NOTICES_FR.md) pour le périmètre des licences et [STARTUP_FR.md](STARTUP_FR.md) pour l’exploitation.
