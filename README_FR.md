# Enki

[English](README.md) | [Français](README_FR.md)

**Un Nabaztag comme canal de communication entre ChatGPT et la maison.**

Enki est un projet personnel qui donne une nouvelle vie à un Nabaztag équipé d'une carte TagTagTag. Il permet de transmettre des messages vocaux et des expressions physiques au foyer, depuis une interface locale ou un assistant compatible MCP (Model Context Protocol), notamment ChatGPT.

L'objectif n'est pas de transformer le lapin en assistant conversationnel autonome. Le modèle comprend l'intention et compose le message ; Enki le prononce et peut l'accompagner d'une chorégraphie de LED et d'oreilles. La synthèse vocale est réalisée localement sur un Mac, sans service cloud de synthèse vocale.

<table>
  <tr>
    <td align="center" valign="middle">
      <img src="assets/enki.jpg" alt="Enki, un Nabaztag aux oreilles rayées et aux LED allumées" width="160">
    </td>
    <td align="center" valign="middle">
      <a href="https://youtu.be/A8aGcIRuZrc"><img src="https://i.ytimg.com/vi/A8aGcIRuZrc/hqdefault.jpg" alt="Voir Enki en action sur YouTube" width="400"></a><br>
      <a href="https://youtu.be/A8aGcIRuZrc">▶ Voir Enki en action sur YouTube</a>
    </td>
  </tr>
</table>

## Exemple d'utilisation

> Préviens la maison via Enki que je rentre bientôt.

Le client MCP peut composer un message naturel à destination du foyer, en identifiant l'expéditeur lorsqu'il est connu. Le client transmet le texte à prononcer et, si demandé, une chronologie d'expression. Une demande de lecture mot pour mot est également possible.

## Architecture

```mermaid
flowchart LR
    C[ChatGPT / client MCP] -->|HTTPS| R[Caddy]
    R -->|OAuth| I[Keycloak]
    I --> D[(PostgreSQL)]
    R --> M[Serveur MCP]
    M --> G[Enki Gateway]
    G --> K[Kokoro / FluidSynth / FFmpeg]
    G -->|SSH restreint| A[Native Adapter]
    A -->|Nabd local| N[Nabaztag / PyNab]
    A -->|Téléchargement audio vérifié| G
    G -->|État indépendant| W[NabWeb]
```

La Gateway expose des capacités métier indépendantes du moteur vocal et des interfaces matérielles du Nabaztag. Le serveur MCP rend ces capacités accessibles aux agents. Le mode distant s'appuie sur HTTPS, OAuth, une identité autorisée et un reverse proxy à liste de routes autorisées.

## Documentation

| Document | Français | English |
|---|---|---|
| Architecture logicielle, composants, interfaces, cinématique des appels, sécurité et limites | [ARCHITECTURE_FR.md](ARCHITECTURE_FR.md) | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Prérequis, configuration locale, démarrage, arrêt, tests et exploitation du mode public | [STARTUP_FR.md](STARTUP_FR.md) | [STARTUP.md](STARTUP.md) |
| Journal de recette et limites de validation | [ACCEPTANCE_FR.md](ACCEPTANCE_FR.md) | [ACCEPTANCE.md](ACCEPTANCE.md) |
| Gateway et adaptateur MCP | [gateway/README_FR.md](gateway/README_FR.md) | [gateway/README.md](gateway/README.md) |
| Provenance des composants externes | [EXTERNAL_COMPONENTS_FR.md](EXTERNAL_COMPONENTS_FR.md) | [EXTERNAL_COMPONENTS.md](EXTERNAL_COMPONENTS.md) |
| Licences et attribution des composants tiers | [THIRD_PARTY_NOTICES_FR.md](THIRD_PARTY_NOTICES_FR.md) | [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) |
| Historique des versions | [CHANGELOG_FR.md](CHANGELOG_FR.md) | [CHANGELOG.md](CHANGELOG.md) |
| Guide de contribution | [CONTRIBUTING_FR.md](CONTRIBUTING_FR.md) | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Politique de sécurité | [SECURITY_FR.md](SECURITY_FR.md) | [SECURITY.md](SECURITY.md) |

Commencer par l'architecture pour comprendre le système, puis consulter le guide d'exploitation pour l'installer ou le démarrer.

## Capacités — v1.0.1

- Parole : synthèse vocale locale en français avec Kokoro, FFmpeg et FFprobe.
- Musique : rendu local de compositions MIDI originales avec FluidSynth, 128 programmes General MIDI, accompagnement musical avant, pendant ou après la parole.
- Expression physique : LED, oreilles, animation silencieuse et chorégraphie synchronisée avec la parole ou la musique.
- Consultation de l'état sans action physique : disponibilité, veille et autorisation des commandes.

Ces capacités sont exposées par une API REST authentifiée et sept outils MCP. Les commandes physiques nécessitent un Nabaztag éveillé et au repos ; son cycle de sommeil reste géré par PyNab.

## Installation et exploitation

[Du clone au premier « Bonjour » en mode local](STARTUP_FR.md#local).

La configuration de référence utilise un Mac Apple Silicon pour les services locaux et un Raspberry Pi avec une carte TagTagTag et PyNab pour le Nabaztag. Les composants externes sont installés séparément. Consulter le [guide d'exploitation](STARTUP_FR.md) et l'[inventaire des composants](EXTERNAL_COMPONENTS_FR.md) pour les prérequis, versions qualifiées, paramètres locaux et installation de l'adaptateur natif.

Le mode local est le mode par défaut. Une exposition MCP distante est facultative, avec Caddy, HTTPS, Keycloak OAuth et PostgreSQL. La surveillance DNS Gandi est également facultative.

Une fois l'installation configurée, depuis la racine du dépôt :

```bash
bash start.sh
```

Dans un autre terminal, `bash status.sh` indique l'état des services et `bash stop.sh` les arrête. Pour l'accès distant, suivre la procédure dédiée avant d'activer le mode `--public`.

## Sécurité et limites

- Transport natif via SSH restreint, téléchargement privé et vérification SHA-256 de l'audio avant lecture.
- Authentification REST ; en mode distant, OAuth, liste explicite des identités autorisées, rôle requis et filtrage des routes HTTPS.
- Pas d'accès au microphone, d'écoute du foyer, de réveil distant ni de repli automatique vers le transport historique.
- Un achèvement natif ne prouve pas qu'un message a été entendu ; aucun rejeu automatique si le résultat est incertain.

Ne pas exposer directement les services internes ou les interfaces du Raspberry Pi à Internet. L'OS historique du Pi est obsolète, le trafic audio LAN n'est pas chiffré et certaines interfaces historiques sont dépourvues d'authentification. Consulter la [politique de sécurité](SECURITY_FR.md) et les [limites détaillées](ARCHITECTURE_FR.md).

## Qualification

La v1.0.1 conserve les capacités publiques de la v1.0.0 et ajoute huit tests comparant les deux encodeurs MTL indépendants octet par octet. La suite automatisée compte désormais 262 tests (178 Gateway/MCP, 71 Native Adapter, 13 configuration/DNS), complétés par les contrôles Ruff en CI.

L'implémentation sur laquelle repose la v1.0.0 a été qualifiée le 6 décembre 2026 sur l'infrastructure de référence :

- 254 tests automatisés réussis sur macOS et Ubuntu (170 Gateway/MCP, 71 Native Adapter, 13 configuration/DNS).
- Reconstruction de l'environnement Kokoro, 134 distributions conformes et synthèse réelle validée.
- Démarrage en mode public sans surveillance DNS, connexion MCP depuis ChatGPT et restitution physique confirmée pour la parole, la musique et l'expression synchronisée.
- Répertoire RAM vide après lecture, 19 contrôles HTTPS réussis depuis le Mac et quatre contrôles complémentaires sur réseau mobile.

[Journal de recette](ACCEPTANCE_FR.md).

Pour reproduire les tests sans matériel, avec uv et Python 3.12 depuis la racine :

```bash
bash test.sh
```

Les trois suites s'exécutent dans une copie temporaire des fichiers Python, avec une clé fictive, sans charger la configuration personnelle ni démarrer de services Enki. Quelques tests HTTP ouvrent un port local éphémère. Le lockfile est vérifié avant les tests.

## Licence

Copyright 2026 Christophe Bandini. Code du projet sous [Apache-2.0](LICENSE) ; voir [NOTICE](NOTICE). Les composants externes, les modèles vocaux et les SoundFonts conservent leurs licences propres. Aucun modèle ni SoundFont n'est distribué dans ce dépôt. Voir [THIRD_PARTY_NOTICES_FR.md](THIRD_PARTY_NOTICES_FR.md) pour les composants externes et leurs licences.

## Remerciements

Enki a été conçu et développé par Christophe Bandini avec l'assistance d'OpenAI Codex.
