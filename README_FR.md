# Enki

[English](README.md) | [Français](README_FR.md)

**Un Nabaztag comme canal de communication entre ChatGPT et la maison.**

Enki est un projet personnel qui donne une nouvelle vie à un Nabaztag équipé d'une carte TagTagTag. Il permet de transmettre des messages vocaux et des expressions physiques au foyer, depuis une interface locale ou un assistant compatible MCP (Model Context Protocol), notamment ChatGPT.

L'objectif n'est pas de transformer le lapin en assistant conversationnel autonome. Le modèle comprend l'intention et compose le message ; Enki le prononce et peut l'accompagner d'une chorégraphie de LED et d'oreilles. La synthèse vocale est réalisée localement sur un Mac, sans service cloud de synthèse vocale.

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

| Document | Contenu |
|---|---|
| [ARCHITECTURE_FR.md](ARCHITECTURE_FR.md) | Architecture logicielle, composants, interfaces, cinématique des appels, sécurité et limites. |
| [STARTUP_FR.md](STARTUP_FR.md) | Prérequis, configuration locale, démarrage, arrêt, tests et exploitation du mode public. |

Commencer par l'architecture pour comprendre le système, puis consulter le guide d'exploitation pour l'installer ou le démarrer. Voir aussi la [provenance des composants](EXTERNAL_COMPONENTS.md), l'[historique des versions](CHANGELOG.md), le [guide de contribution](CONTRIBUTING.md) et la [politique de sécurité](SECURITY.md).

## État du projet — distribution de v0.9.0 Reliability

Distribution indépendante : 254 tests automatisés réussis le 6 décembre 2026 (170 Gateway/MCP, 71 Native Adapter, 13 configuration/DNS). La distribution indépendante a également réussi le démarrage public sur l'infrastructure de référence, sans le DNS Updater facultatif, et la recette MCP distante de parole, musique originale et expression musicale synchronisée, avec achèvement natif vérifié et restitution physique confirmée par l'utilisateur. Les recettes historiques ci-dessous concernent l'installation de référence initiale. Le répertoire RAM était vide après lecture, les 19 contrôles HTTPS depuis le Mac ont réussi et quatre contrôles supplémentaires sur réseau mobile ont été confirmés par l'utilisateur. Ces résultats ciblés ne constituent ni une qualification sur machines vierges ni un audit exhaustif d'exposition externe.

- Synthèse vocale locale en français avec Kokoro, FFmpeg et FFprobe ; 2 000 caractères maximum, 240 secondes audio maximum.
- Six capacités physiques REST/MCP : parole, LED, oreilles, animation silencieuse, expression synchronisée et musique originale ; un septième outil MCP consulte l'état sans action physique.
- Native Adapter de référence via SSH restreint, vérification SHA-256 avant lecture de l'audio, chorégraphies locales et autonomie de PyNab.
- Lecture et chorégraphies validées physiquement ; recette native les 5–6 décembre 2026. Bilan final : 170 tests Gateway/MCP et 71 tests natifs.
- Gateway REST authentifiée et distribution audio à accès limité.
- MCP local et distant, OAuth Keycloak, MFA et PostgreSQL.
- Reverse proxy Caddy, certificat public Let's Encrypt, surveillance DNS Gandi facultative et supervision des services.
- Découverte et invocation du MCP depuis ChatGPT validées ; reformulation et restitution physique distante validées le 1er décembre 2026 par l'utilisateur.

Le statut d'une commande ne garantit pas que le message a été entendu. Le projet ne met en œuvre ni écoute du foyer ni accès au microphone. Le transport natif de référence ne nécessite pas NabBlockly ; ne pas exposer directement les interfaces historiques à Internet.

## Tests sans matériel

Depuis la racine du dépôt, avec uv et Python 3.12 :

```bash
bash test.sh
```

Les trois suites utilisent une copie temporaire des seuls fichiers Python et une clé fictive, sans charger la configuration personnelle ni démarrer de service. Quelques tests HTTP ouvrent un port local éphémère. Le lockfile est vérifié avant les tests.

## Musicality (v0.7.0)

Synthèse originale MIDI locale, mixage parole/musique et chorégraphies musicales. Rendu local et lecture REST validés par l'utilisateur le 4 décembre 2026 ; recette finale MCP, synchronisation musicale et tests de non-régression validés par l'utilisateur le 5 décembre 2026.

Les secrets, adresses LAN et paramètres de déploiement sont définis dans une configuration locale non versionnée. Le nom DNS public et les paramètres OAuth correspondants sont configurables ; le DNS Updater Gandi est facultatif. Les mécanismes de sécurité et leurs limites sont détaillés dans la documentation d'architecture.

---

## Historique des recettes

Les décomptes de tests des jalons ci-dessous sont historiques ; le bilan final de la v0.9.0 est de 241 tests. Projet personnel, indépendant de tout usage professionnel.

## Presence (v0.8.0)

Consultation de l'état via REST et MCP (sept outils au total), supervision et diagnostics locaux. Les commandes physiques sont refusées si Enki n'est pas idle ou si les deux sources d'état ne concordent pas. Depuis v0.9.0, l'adaptateur natif est la source primaire, corroborée par NabWeb ; NabBlockly était la source primaire historique. Aucun réveil distant via l'API ; SSH applicatif strictement limité à l'adaptateur. Le cycle de sommeil natif reste autonome. La disponibilité du processus est distincte de la santé des dépendances. Les 92 tests unitaires et le rendu silencieux des 128 programmes General MIDI ont été validés par l'utilisateur le 5 décembre 2026.

## Family Access (v0.8.1)

Sessions OAuth offline configurées dans Keycloak : 90 jours d'inactivité, maximum 365 jours, jetons d'accès de 5 minutes et rotation des refresh tokens. La persistance de la connexion existante après redémarrage a été validée par l'utilisateur. La durée maximale n'est pas une garantie de reconnexion transparente côté client.

Liste explicite des UUID autorisés via ENKI_ALLOWED_SUBS (ou ancien ENKI_ALLOWED_SUB, jamais les deux). Le rôle enki:speak reste obligatoire. Validation partagée entre superviseur et MCP. 94 tests unitaires réussis et démarrage public validé avec la liste. La recette OAuth de bout en bout avec une seconde identité et sa révocation n'a pas été démontrée : le compte ChatGPT gratuit familial ne permet pas l'installation du MCP personnalisé dans le parcours testé. Aucun partage ni publication du plugin.

## Reliability (v0.9.0)

Jalon 9.6 — Verified Audio Delivery validé le 5 décembre 2026 : 153 tests Gateway/MCP et 64 tests de l'adaptateur natif réussis (217 au total). Une phrase courte et le poème intégral *Le Dormeur du val* ont été entendus par l'utilisateur après un retour MCP `completed` attestant explicitement la vérification d'intégrité. Le répertoire RAM était vide après lecture.

Lorsque le transport natif vérifié est activé, le lapin télécharge et vérifie l'intégralité du fichier audio avant lecture locale. Aucun repli automatique vers le streaming ni nouvelle tentative automatique en cas de résultat incertain. Au jalon 9.6, l'audio avec chorégraphie conservait le transport historique. Voir les guides d'architecture et d'exploitation pour la configuration et les limites.

### Jalon 9.7 — Verified Audio & Choreography

Recette physique des 5–6 décembre 2026 : parole avec LED et oreilles, musique originale chorégraphiée, parole sur fond musical après correction du gain et parole suivie d'un outro synchronisé sur la musique. Toutes les commandes ont retourné un achèvement natif vérifié et l'utilisateur a confirmé la restitution physique. Le répertoire RAM était vide ensuite. 71 tests adaptateur et 159 tests Gateway/MCP réussis, dont la suite Gateway après correction du gain. Le test supplémentaire de non-régression du gain explicite a ensuite réussi.

La configuration de référence active les sept flags natifs dans `gateway/.env.example`, dont `ENKI_NATIVE_VERIFIED_EXPRESSION=on` ; installer d'abord l'adaptateur et suivre le guide d'exploitation. Le MP3 final mixé et complété par des silences est vérifié avant lecture. Le volume musical représente désormais un multiplicateur d'amplitude explicite pour tous les placements, sans atténuation cachée du fond musical. Pas de mesure acoustique indépendante ni de garantie d'égalité de volume perçu.

### Recette de sécurité — 6 décembre 2026

Configuration de référence native intégrale, SSH restreint, audio vérifié, pare-feu Pi persistant, exposition HTTPS filtrée et nettoyage des répertoires audio orphelins validés sur l'installation de référence. 169 tests Gateway/MCP et 71 tests adaptateur natif réussis (240 cumulés). Les limites demeurent : OS Pi obsolète, audio LAN non chiffré, interface PyNab LAN non authentifiée, absence de confirmation acoustique indépendante. Voir ARCHITECTURE_FR.md et STARTUP_FR.md. Audit ciblé, non exhaustif.

## Recette finale v0.9.0

6 décembre 2026 : revue ciblée de résilience et d'exploitation, contrôle de santé HTTP 200, correction du contrôle des dépendances et test de non-régression associé. 170 tests Gateway/MCP et 71 tests Native Adapter réussis (241 au total). Les recettes physiques précédentes restent applicables. Tous les scénarios de panne n'ont pas été reproduits sur le matériel.

## Licence

Copyright 2026 Christophe Bandini. Code du projet sous [Apache-2.0](LICENSE) ; voir [NOTICE](NOTICE). Les composants externes, les modèles vocaux et les SoundFonts conservent leurs licences propres. Aucun modèle ni SoundFont n'est distribué dans ce dépôt. Voir [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) pour les composants externes et leurs licences.
