# Enki — Architecture logicielle

[English](ARCHITECTURE.md) | [Français](ARCHITECTURE_FR.md)

Référence : v0.9.0 — Reliability, recette finale du 6 décembre 2026 (241 tests automatisés réussis sur l'installation de référence). La distribution générique a ensuite réussi 254 tests automatisés (dont 13 de configuration/DNS) ; la recette de bout en bout de son déploiement reste à effectuer. Les sections suivantes décrivent le code de la distribution, et les recettes datées conservent les preuves historiques.

## 1. Architecture générale

```mermaid
flowchart TD
  subgraph MAC["Mac — macOS"]
    I["MCP Inspector — navigateur + proxy Node.js"]
    M["Enki MCP Server — Python / FastMCP"]
    G["Enki Gateway — FastAPI / Uvicorn / Pydantic"]
    K["Kokoro-FastAPI — Kokoro v1 / PyTorch"]
    F["FFmpeg / FFprobe — audio"]
    FS["FluidSynth / SoundFont"]
    G -->|"MIDI"| FS --> F
    A["AudioHandler — ThreadingHTTPServer"]
    S["Stockage temporaire privé"]
    SUP["start.sh / supervise.py"]
    I -->|"MCP stdio ou Streamable HTTP :8001"| M
    KC["Keycloak production — :8081"]
    DB["PostgreSQL 17 — loopback:5432"]
    KC --> DB
    RP["Caddy — LAN:8443"]
    RP --> KC
    RP --> M
    D["DNS Updater — optionnel"]
    I -->|"OAuth"| KC
    M -->|"JWKS / validation JWT"| KC
    SUP -.-> M
    SUP -.-> KC
    SUP -.-> D
    M -->|"REST / Bearer / localhost:8000"| G
    G -->|"HTTP / JSON / localhost:8880"| K
    K -->|"MP3 brut"| G
    G -->|"Sous-processus"| F
    F -->|"MP3 normalisé"| S
    G -->|"Registre des jetons / mémoire partagée"| A
    A --> S
    SUP -.->|"Cycle de vie"| G
    SUP -.->|"Cycle de vie"| K
  end
  subgraph RABBIT["Nabaztag — réseau domestique"]
    NA["Native Adapter — commande SSH forcée"]
    RAM["/dev/shm/enki-audio"]
    N["NabBlockly — HTTP 8080 (historique)"]
    W["NabWeb — HTTP 80"]
    P["PyNab / nabd"]
    OS["Raspbian Buster / Raspberry Pi Zero W ARMv6"]
    H["Carte TagTagTag 2019"]
    NA -->|TCP 10543 loopback| P
    NA --> RAM
    P --> RAM
    N --> P --> OS --> H
    W --> P
    H --> SP["Haut-parleur"]
    H --> LED["LED"]
    H --> E["Oreilles"]
    H --- MIC["Microphone — hors périmètre"]
  end
  G -->|"SSH 22 / JSON"| NA
  G -->|"HTTP 80 / état indépendant"| W
  G -.->|"HTTP 8080 / mode historique explicite"| N
  NA -->|"HTTP GET 8765 / SHA-256"| A
  P -.->|"HTTP GET / historique"| A
  D -->|"HTTPS sortant / contrôle réseau"| GD["Gandi LiveDNS + ipify"]
  C["ChatGPT"] -->|"HTTPS 443"| NAT["Routeur domestique NAT TCP 443 vers 8443"] --> RP
```

Le mode public expose uniquement Caddy via NAT TCP 443 vers 8443, avec certificat Let's Encrypt obtenu par TLS-ALPN-01. MCP et Keycloak restent sur loopback. Caddy refuse les routes hors liste autorisée.

## 2. Inventaire des composants

| Composant | Technologie | Responsabilité | Origine |
|---|---|---|---|
| Keycloak | Java / OIDC | Fournisseur d'identité (production, PostgreSQL) | Externe |
| Caddy | Reverse proxy HTTPS | TLS ACME et filtrage des routes | Externe |
| PostgreSQL | PostgreSQL 17 | Stockage durable Keycloak | Externe |
| DNS Updater | Python / HTTPX / Trousseau macOS | Vérification et actualisation conditionnelle d'un A record Gandi | Projet |
| MCP Inspector | Node.js / npm | Client et proxy de test MCP | Externe |
| Enki MCP Server | Python / SDK MCP / FastMCP | Six capacités physiques et une consultation d'état | Projet |
| Enki Gateway | Python / FastAPI | Gouvernance et orchestration des commandes | Projet |
| Uvicorn | ASGI | Serveur HTTP de la Gateway | Externe |
| Pydantic | Python | Validation des entrées | Externe |
| HTTPX | Python | Appels HTTP sortants | Externe |
| AudioHandler | ThreadingHTTPServer | Distribution audio filtrée, jetons et expiration | Projet |
| Kokoro-FastAPI | Python / FastAPI | Interface de synthèse vocale | Externe |
| Kokoro v1 | PyTorch | Modèle vocal, voix française ff_siwis | Externe |
| Encodeur MTL | Python | Chronologie bornée LED et oreilles, sans I/O | Projet |
| Encodeur MIDI et rendu musical | Python / FluidSynth / SoundFont | Compositions originales, mixage et synchronisation | Projet / externe |
| Stockage audio privé | Python / flock | Répertoire par instance, purge des jetons et orphelins | Projet |
| FFprobe | Binaire natif | Mesure de durée audio | Externe |
| FFmpeg | Binaire natif | Gain +12 dB par défaut, limiteur, mono, 44,1 kHz, MP3 64 kbit/s | Externe |
| Superviseur | Bash / Python | Démarrage, disponibilité et arrêt des services | Projet |
| Native Adapter | Python 3 / SSH restreint | Validation locale, téléchargement vérifié, encodage MTL et exécution Nabd | Projet |
| Native Transport | Python / OpenSSH | Invocation SSH bornée et validation du résultat | Projet |
| NabWeb | PyNab / HTTP | Corroboration indépendante de l'état | Externe |
| NabBlockly | Logiciel embarqué | Interface HTTP historique de commande (mode explicite) | Externe |
| PyNab / nabd | Python | Gestion des séquences et pilotage du lapin | Externe |
| Raspbian Buster | Linux ARMv6 | Système embarqué du Pi Zero W | Externe |
| uv | Gestionnaire Python | Dépendances et environnements isolés | Externe |

## 3. Cinématique d'un appel

### Chemin natif de référence

```mermaid
sequenceDiagram
    participant C as Client MCP
    participant M as MCP Server
    participant G as Gateway
    participant W as NabWeb
    participant A as AudioHandler
    participant N as Native Adapter
    participant P as Nabd
    C->>M: Appel outil
    M->>G: POST REST + Bearer
    Note over G: Validation, désactivation, verrou, fréquence
    G->>N: SSH state
    N->>P: TCP 10543 state
    P-->>N: state
    N-->>G: state
    G->>W: GET /system-info/
    W-->>G: state
    Note over G: Concordance idle ; génération, mixage, padding, taille et SHA-256
    G->>N: SSH state
    N-->>G: state
    G->>W: GET /system-info/
    W-->>G: state
    Note over G: Nouvelle concordance idle requise
    G->>A: Jeton temporaire
    G->>N: SSH verified_audio / verified_expression
    N->>P: Contrôle idle
    N->>A: GET /audio/TOKEN.mp3
    A-->>N: MP3
    Note over N: Taille, SHA-256, stockage RAM privé
    N->>P: Contrôle idle puis séquence locale
    P-->>N: Réponse corrélée
    N-->>G: status / request_id / audio_verified
    G-->>M: status / message_id / detail
    M-->>C: Résultat MCP
    Note over G,N: Aucun rejeu ni repli automatique
```

### Chemin historique explicitement configuré

```mermaid
sequenceDiagram
    participant C as Client MCP
    participant M as MCP Server
    participant G as Gateway
    participant K as Kokoro
    participant F as FFmpeg
    participant A as AudioHandler
    participant E as Enki
    C->>M: tools/call enki_speak(text)
    M->>G: POST /v1/speech + Bearer
    Note over G: Authentification, validation, désactivation, verrou, fréquence
    G->>K: POST /v1/audio/speech
    K-->>G: MP3 brut
    G->>F: Normalisation audio
    F-->>G: MP3 temporaire
    Note over G: FFprobe mesure la durée audio
    G->>A: Enregistrement du jeton et expiration 600 s
    G->>E: PUT /api/command avec URL .mp3
    alt HTTP 2xx
        E-->>G: Réponse positive
        G-->>M: submitted + message_id
    else Réponse incertaine après envoi possible
        G-->>M: unknown + message_id + avertissement
    end
    M-->>C: Résultat MCP
    E->>A: GET /audio/JETON.mp3
    A-->>E: MP3 si IP et jeton autorisés
    Note over E: Lecture physique
```

### Résultats et erreurs

- `completed` : achèvement natif corrélé ; pour les opérations vérifiées, preuve explicite audio_verified=true. Pas de preuve acoustique ni de réception humaine.
- `submitted` : accusé positif du chemin NabBlockly historique, sans preuve d'exécution.
- `rejected`, `failed`, `canceled`, `expired` : refus, échec, annulation ou expiration retournés par le transport ; aucun outil d'annulation n'est exposé.
- `unknown` : issue incertaine ; ne jamais rejouer automatiquement. Peut ne pas avoir de message_id si la réponse Gateway est perdue.
- HTTP 401 : clé REST absente/invalide ; 409 : état connu non idle ; 422 : validation ; 429 : verrou ou fréquence ; 503 : désactivation ou état inaccessible/inconnu ; 502 : échec identifié avant soumission possible dans le chemin audio. Les réponses HTTP non-200 deviennent des erreurs MCP génériques. Les erreurs de transport et certains JSON invalides deviennent unknown ; toutes les anomalies de format ne sont pas couvertes.

## 4. Interfaces et protocoles

| Interface | Protocole | Port / transport |
|---|---|---|
| Navigateur vers Inspector | HTTP local | 6274 par défaut observé |
| Inspector vers MCP Server | MCP / JSON-RPC 2.0 | stdio ou 127.0.0.1:8001/mcp (OAuth) |
| Inspector / MCP vers Keycloak | OAuth / OIDC / JWKS | 127.0.0.1:8081 |
| DNS Updater vers Gandi / ipify | HTTPS sortant | 443 |
| MCP Server vers Gateway | REST / JSON / Bearer | 127.0.0.1:8000 |
| Gateway vers Kokoro | API HTTP compatible OpenAI / JSON | 127.0.0.1:8880 |
| Gateway vers FFmpeg | Sous-processus | Local |
| Gateway vers AudioHandler | Mémoire partagée et fichiers | Même processus |
| Gateway vers Native Adapter | SSH, JSON borné sur stdin/stdout | TCP 22, clé dédiée |
| Native Adapter vers Nabd | Protocole natif JSON | 127.0.0.1:10543 |
| Gateway vers NabWeb | HTTP GET /system-info/ | TCP 80, corroboration |
| Gateway vers NabBlockly (historique) | HTTP PUT / form URL encoded | Enki:8080 |
| Native Adapter (ou Nabd en mode streaming) vers AudioHandler | HTTP GET / MP3 | Mac LAN:8765 |

Les IP réelles du réseau domestique sont dans la configuration locale non versionnée. La Gateway et Kokoro sont liés à localhost. Le serveur audio écoute sur l'IP LAN configurée du Mac. En mode stdio, le SDK MCP utilise les flux standard du processus lancé par son client. En mode HTTP, MCP et Keycloak restent liés à loopback. Inspector possède son propre proxy de test.

## 5. Périmètres de confiance

```mermaid
flowchart TB
    CLOUD["Internet / ChatGPT"]
    subgraph LAN["Réseau domestique"]
      subgraph MAC["Mac"]
        subgraph LOCAL["Périmètre local"]
          M["MCP stdio / HTTP 8001 OAuth"]
          KC["Keycloak 8081 — production"]
          M --> KC
          G["REST 8000 / Bearer"]
          K["Kokoro 8880"]
          F["FFmpeg"]
          M --> G --> K
          G --> F
        end
        A["Audio 8765 / IP source + jeton"]
      end
      subgraph PI["Raspberry Pi — pare-feu local"]
        NA["Native Adapter / SSH 22"]
        P["Nabd / loopback 10543"]
        E["NabBlockly 8080 / historique"]
        W["NabWeb 80"]
        NA --> P
        E --> P
      end
      G -->|"SSH / clé dédiée"| NA
      G -->|"HTTP 80"| W
      G -.->|"HTTP 8080 / historique"| E
      NA -->|"HTTP / jeton + intégrité"| A
    end
    CLOUD -->|"HTTPS 443 via NAT"| RP["Caddy LAN 8443"]
    RP --> M
    RP --> KC
```

L'API NabBlockly reste non authentifiée : la Gateway contrôle uniquement les commandes qui transitent par elle. L'interface Web du Pi ne fait pas partie de l'interface MCP publique. Avec le pare-feu qualifié, seul le Mac réservé peut accéder à NabBlockly 8080 ; l'interface Web LAN sur le port 80 reste non authentifiée. Le filtrage IP et les jetons ne sécurisent pas l'ensemble du Nabaztag et ne chiffrent pas le trafic. Les adresses LAN doivent rester stables.

### 5.1 Native Adapter — proxy technique embarqué

Le composant `native/native_adapter.py` est installé sur le Raspberry Pi et exécuté à la demande par SSH, sans daemon supplémentaire ni nouveau port. `gateway/native_transport.py` est son client. La Gateway conserve la gouvernance métier ; le proxy traduit un contrat restreint en séquences Nabd locales, sans exposer Nabd au réseau. Il ne modifie ni PyNab, ni le sommeil, ni les services autonomes.

| Opération | Champs en plus de operation | Rôle |
|---|---|---|
| state | aucun | Lecture de l'état |
| leds | colors, duration | LED bornées |
| ears | left, right, duration | Oreilles bornées |
| animate | animation, duration | Chronologie structurée |
| audio | token, duration | Streaming historique explicite |
| verified_audio | token, duration, size, sha256 | Téléchargement et intégrité avant lecture |
| verified_expression | token, duration, size, sha256, animation, animation_duration | Audio vérifié et MTL local dans une séquence unique |
| blue_test | aucun | Test de mise en service historique |

Une requête JSON UTF-8 terminée par un saut de ligne (32 Kio maximum), une réponse JSON sur stdout. Pas de shell arbitraire, chemin audio fourni par le client, URL libre ni MTL brut. Jeton de 43 caractères, empreinte SHA-256 hexadécimale minuscule, taille de 1 octet à 2 Mio, durée audio positive jusqu'à 240 s. L'animation est bornée à 120 événements, 60 s actives et inclut les contraintes de stabilisation des oreilles. L'origine HTTP est lue dans un fichier root local ; pas de redirection. Le verrou natif commun est pris sur le script installé. Les résultats d'exécution portent un request_id corrélé et un statut completed, canceled, expired, failed, rejected ou unknown ; pour l'audio vérifié, completed exige audio_verified=true. Les refus précoces peuvent ne pas avoir d'identifiant. Aucun résultat n'atteste indépendamment la restitution acoustique. La procédure d'installation et de retrait figure dans [STARTUP_FR.md](STARTUP_FR.md).

## 6. Cartographie du dépôt et de l'installation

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
│   ├── gateway.py                  REST et serveur audio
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

Hors Git : .runtime/, gateway/.env, gateway/.api-key, gateway/.speech-disabled, gateway/.venv/, Kokoro-FastAPI/ et ses modèles/environnement, music/soundfonts/ et les répertoires audio temporaires. Sur le Pi : /opt/enki-adapter/native_adapter.py et audio-origin, compte/clé SSH restreints, /dev/shm/enki-audio (tmpfiles) et pare-feu local. Ces éléments de déploiement ne sont pas installés automatiquement par Git.

Le superviseur démarre Kokoro et Gateway par défaut ; --oauth ajoute PostgreSQL, Keycloak et MCP HTTP ; --dns ou --dns-apply ajoute le DNS Updater. --public ajoute OAuth et Caddy ; la surveillance DNS Gandi exige --dns (lecture seule) ou --dns-apply (écriture conditionnelle). Le client stdio conserve son propre processus. Les environnements Kokoro et Gateway sont isolés. Vérifier la cohérence du lockfile versionné avant le tag.

## 7. Gouvernance et sécurité

La configuration de référence active les sept flags natifs : STATE, LEDS, EARS, ANIMATION, AUDIO, VERIFIED_AUDIO, VERIFIED_EXPRESSION (préfixe ENKI_NATIVE_). Le code garde les valeurs par défaut à off pour compatibilité ; utiliser le modèle .env.example. Les options LEDS/EARS/ANIMATION/AUDIO exigent STATE ; VERIFIED_AUDIO exige AUDIO ; VERIFIED_EXPRESSION exige VERIFIED_AUDIO et ANIMATION. Aucun repli automatique. Le mode public utilise ENKI_PUBLIC_HOST, valide l'issuer HTTPS et l'audience/resource MCP par rapport à ce nom et exige un client OAuth explicitement configuré. Le domaine Caddy est transmis par le superviseur ; la configuration Keycloak doit correspondre. La gestion du DNS est facultative ; si activée, ENKI_DNS_ZONE et ENKI_DNS_RECORD doivent désigner le nom public. Voir le guide d'exploitation.

| Protection | Responsable |
|---|---|
| Consentement explicite à commander Enki | Client MCP / agent (à faire appliquer) |
| Description des usages | MCP Server |
| Validation des paramètres | SDK MCP et Gateway |
| Authentification Bearer | Gateway |
| JWT OAuth HTTP | MCP : RS256, issuer, audience, client, sujet autorisé, expiration, type Bearer et rôle enki:speak |
| Garde-fou DNS | MAC passerelle locale, interface physique, routes IPv4, double contrôle avant écriture |
| Limitation de fréquence | Gateway : 5 s après le résultat natif certain ; réservation conservatrice supplémentaire si résultat incertain ; en mode historique, au moins la durée nominale réservée |
| Concurrence | Gateway : un verrou commun à toutes les commandes |
| Désactivation locale | Gateway et AudioHandler |
| Accès au MP3 | AudioHandler : IP Enki + jeton aléatoire |
| Expiration | AudioHandler : 600 s |
| Suppression des MP3 | Gateway : expiration, arrêt normal et purge des orphelins marqués ; adaptateur : RAM et purge sur requête |
| Transport natif | SSH restreint, validation indépendante et verrou local |
| Intégrité audio | SHA-256 et taille contrôlés sur le Pi avant lecture |
| Confidentialité normale des logs TTS | Kokoro : API_LOG_LEVEL=WARNING |
| Hugging Face | HF_HUB_OFFLINE=1 et HF_HUB_DISABLE_TELEMETRY=1 pour Kokoro |
| Arrêt des services | Superviseur |
| Isolation réseau | Bindings locaux, routeur, filtrage Caddy et pare-feu IPv4/IPv6 du Pi |

Le texte est limité à 2 000 caractères et l'audio final à 240 secondes. Le rôle OAuth enki:speak autorise les sept outils MCP (six capacités physiques et la consultation d'état), sans permission distincte par outil. Le mode stdio local repose sur l'accès au poste et la clé REST, sans OAuth. La voix et les réglages audio sont gérés par la Gateway. Le jeton audio est un secret temporaire distinct de la clé REST. Les descriptions MCP ne constituent pas une autorisation technique. Le dispositif de désactivation ne garantit pas l'interruption d'une lecture en cours. Les avertissements et exceptions de Kokoro peuvent encore contenir des données sensibles ; un arrêt brutal peut laisser des fichiers temporaires. Aucun accès au microphone n'est ajouté par ce projet.

### OAuth et DNS : limites actuelles

Realm enki, client OAuth confidentiel configuré (par exemple enki-chatgpt), PKCE S256, MFA, rôle enki:speak et sujet UUID dans une liste explicite. Issuer HTTPS public et audience exacte de la ressource MCP, JWKS sur loopback. La validation resource du SDK est désactivée au profit du contrôle explicite de l'audience JWT. Access token 5 min, rotation des refresh tokens ; révocation non immédiate des access tokens déjà émis. Keycloak en production avec PostgreSQL 17, administration locale uniquement ; secret DB dans le trousseau macOS. Caddy autorise MCP, métadonnées et routes OAuth nécessaires, refuse le reste. Le mode public contrôle périodiquement l'interface physique, la MAC de la passerelle domestique et la disponibilité de l'adresse LAN réservée ; ce garde-fou ne garantit pas une isolation instantanée. Sans DNS Updater, il ne dépend pas de Gandi ni d'ipify et ne vérifie pas les routes vers ces services.

Le DNS Updater utilise le jeton Gandi stocké dans le trousseau macOS. Service facultatif : lecture seule avec --dns, écriture uniquement avec --dns-apply, sur l'enregistrement A unique existant défini par ENKI_DNS_ZONE et ENKI_DNS_RECORD ; le TTL est conservé. Pour toute opération DNS, les routes vers Gandi et ipify sont contrôlées avant l'accès, ainsi qu'avant une écriture. Une surveillance toutes les 300 s est optionnelle. Les routes et la MAC constituent des garde-fous contre les déplacements, pas une preuve cryptographique ni une détection exhaustive des VPN. Le changement réel d'IP et l'écriture Gandi restent à valider. Le jeton peut avoir des droits plus larges que l'enregistrement ciblé par le code.

### Délais de réponse

Kokoro : 240 s de timeout HTTPX ; FluidSynth : 60 s ; chaque FFmpeg : 30 s ; FFprobe : 15 s. MCP vers Gateway : connexion 5 s, lecture 600 s pour une commande ; état connexion 2 s, lecture 10 s. Transport SSH : connexion 3 s, attente du verrou jusqu'à 8 s, appel état 8 s ; appel audio vérifié/expression : durée audio +70 s ; les opérations silencieuses utilisent leur durée nominale +25 s. NabBlockly historique : connexion 5 s, lecture durée nominale +30 s. Le téléchargement natif utilise un budget de 30 s vérifié entre lectures et un timeout socket de 5 s ; ce n'est pas une garantie absolue de durée totale. En cas d'issue incertaine audio vérifiée, la Gateway réserve jusqu'au plus tard entre l'instant du résultat et le début de l'appel + durée audio +65 s, puis applique la marge de 5 s. Pour les opérations natives silencieuses incertaines : durée nominale +15 s avant marge, et pour le streaming natif : durée audio +25 s avant marge. Les jetons restent disponibles jusqu'à expiration si l'issue audio est incertaine. Les délais des clients peuvent être plus courts. Les timeouts HTTPX sont par phase/inactivité. Aucun texte, jeton ou URL audio n'est volontairement ajouté aux logs d'erreur Gateway.

Le mode hors ligne Hugging Face a été testé avec les modèles préinstallés, y compris la parole. Il ne garantit pas l'absence de tout trafic sortant (notamment uv). Le contrôle des poids et la reproductibilité de l'environnement Kokoro dépendent aussi du dépôt externe et des modèles locaux.

## 8. Capacités métier et contrat d'expression

La v0.9.0 expose six capacités physiques en POST et une consultation d'état en GET. Les autres endpoints locaux de supervision figurent dans Presence.

| REST | MCP | Responsabilité |
|---|---|---|
| /v1/speech | enki_speak | Parole seule |
| /v1/leds | enki_set_leds | Cinq LED |
| /v1/ears | enki_move_ears | Deux oreilles |
| /v1/animate | enki_animate | Chronologie silencieuse |
| /v1/music | enki_play_music | Composition musicale originale, avec chorégraphie facultative |
| /v1/express | enki_express | Parole avec musique et/ou chorégraphie synchronisées |
| /v1/state | enki_get_state | État, disponibilité et activation des commandes (lecture seule) |

Les six capacités physiques partagent le verrou, l'authentification REST et l'interrupteur local. La consultation d'état est authentifiée mais ne déclenche aucune action physique. Les coordonnées left/right sont anatomiques, du point de vue d'Enki : oreille gauche moteur 1, droite moteur 0 ; LED gauche 1, droite 3. Les angles sont arrondis au pas nominal de 11,25 degrés, entre 0 et 90 degrés. Les couleurs utilisent #RRGGBB. L'endpoint LED direct exige les cinq couleurs nommées individuellement ; dans une chronologie, all est exclusif des noms individuels.

Une animation contient 1 à 120 événements strictement ordonnés sur une grille de 100 ms, avant la fin active (1 à 60 s). Les états omis sont conservés dans la chronologie. Deux changements d'une même oreille doivent être séparés d'au moins 2 s, retour automatique compris. Les LED utilisées sont éteintes et les oreilles sollicitées ramenées à la verticale en fin de chronologie, suivie de 10 s de stabilisation si des oreilles sont utilisées. L'endpoint élémentaire ears conserve son délai de retour de 3 s. Les animations sont traduites en MTL localement, sans accepter d'opcodes bruts ni de ressources externes.

Express valide la chronologie avant synthèse, mesure le MP3, calcule sa durée active (au moins 2 s après le dernier événement, au plus 60 s), puis ajoute du silence si nécessaire pour couvrir la chorégraphie et sa stabilisation. Dans la configuration native de référence, la Gateway transmet les métadonnées du MP3 final et la chronologie structurée au Native Adapter, qui vérifie l'audio et construit une séquence Nabd unique avec audio local et choreography. La synchronisation est nominale, pas une confirmation physique ni un alignement mot à mot. Le test REST combiné a réussi ; la recette MCP complète après correction anatomique a été validée par l'utilisateur le 4 décembre 2026.

Le moteur vocal et les interfaces matérielles sont substituables derrière les contrats d'API, sous réserve d'adaptations. Le consommateur n'a pas à connaître FFmpeg, les IP ou les détails de PyNab.

La parole REST accepte également speed (0,5–2) et volume_db (0–12 dB, défaut +12) ; MCP expose uniquement le texte pour la parole. La musique est composée sous forme de notes MIDI structurées, rendue localement par FluidSynth et FFmpeg. Une chorégraphie musicale facultative est exprimée en temps musicaux (beats). Express accepte un accompagnement intro, background ou outro et une chronologie en secondes ou relative à la musique, jamais les deux. Le gain musical explicite (0,05–1,0, défaut 1,0) est identique pour tous les placements. Le fond commence avec la parole, joue une seule fois sans boucle et le mixage conserve la durée de la piste la plus longue. Les notes utilisent note, beat, duration et velocity (80 par défaut), la grille de 1/480 de temps et les noms General MIDI ; les chevauchements de notes de même hauteur sur une piste sont refusés. Les détails et limites figurent dans les sections Musicality et Reliability.

## 9. Limites de validation

Voir la recette de sécurité du 6 décembre 2026 en fin de document pour les risques résiduels et les limites des contrôles.

## 10. Principes d'architecture et Smart Proxization

| Concept | Enki |
|---|---|
| Entité représentée | Enki |
| Proxy métier / point de contrôle | Enki Gateway |
| Capacités | Parler, éclairer, bouger, animer, jouer de la musique, exprimer et consulter l'état |
| Proxy technique embarqué | Native Adapter (client Native Transport) |
| Backends techniques | Nabd/PyNab, NabWeb, Kokoro, FluidSynth, FFmpeg ; NabBlockly en mode historique |
| Gouvernance | Authentification, validation, limitation de fréquence, verrou et désactivation |
| Interface agentique | MCP Server |
| Consommateur intelligent | ChatGPT |

Les modèles raisonnent. MCP expose les capacités. Les API gouvernent et orchestrent. Les systèmes exécutent.

Voir également [STARTUP_FR.md](STARTUP_FR.md) pour l'exploitation.

## Extension v0.7.0 — Musicality

Recette historique : les décomptes de tests et paramètres d'époque ne constituent pas les valeurs attendues de la v0.9.0.

Le module music.py encode exclusivement des compositions structurées en MIDI format 1 (128 programmes GM, 1–8 pistes, 1024 notes au total, 40–240 BPM, 60 secondes nominales). Pas de catalogue ni de téléchargement musical. music_renderer.py rend localement via FluidSynth et une SoundFont, puis FFmpeg (MP3 mono 44,1 kHz, 64 kbit/s) et FFprobe. Les fichiers intermédiaires sont temporaires. Le mixage intro/background/outro conserve un seul MP3 ; en v0.8.x, background joue une fois à 25 % du gain demandé, sans boucle (atténuation implicite supprimée au jalon 9.7). Verrou, jetons et autorisation restent communs ; le chemin natif renvoie les résultats d'exécution décrits en section 3.

POST /v1/music accepte tempo, tracks et musical_animation facultative. POST /v1/express accepte text, animation facultative en secondes, music facultatif (tempo, tracks, placement, volume) et musical_animation facultative en beats ; au moins animation ou music est requis. Les deux timelines sont mutuellement exclusives. Les beats sont relatifs au début de la musique, arrondis au dixième de seconde ; en outro le décalage de la parole est mesuré. Les limites des oreilles et la fenêtre active de 58 secondes restent applicables. Synchronisation nominale, pas de garantie de précision physique. MCP expose enki_play_music(composition, musical_animation) et enrichit enki_express. La SoundFont reste locale et non versionnée. Aucun nouveau service permanent ni changement OAuth.

## Extension v0.8.0 — Presence

Recette historique : les décomptes de tests et paramètres d'époque ne constituent pas les valeurs attendues de la v0.9.0.

- GET /v1/live : réponse locale sans I/O externe, utilisée par le superviseur au démarrage.
- GET /v1/health : santé agrégée, HTTP 200 même si degraded ; Gateway, Enki, parole et musique.
- GET /v1/state (Bearer) : state, available, commands_enabled ; enki_get_state est le septième outil MCP.
- GET /v1/diagnostics (Bearer) : version, état NabWeb, clients, oreilles, présence matérielle audio/RFID et dépendances. Pas de diagnostic exposé via MCP.
- À l'origine, état primaire via GET /api/state de NabBlockly. En v0.9.0 de référence, l'état primaire vient de l'adaptateur natif ; GET /system-info/ de NabWeb est toujours interrogé sans cache pour le corroborer. Désaccord ou source inaccessible : unknown. Seuls les diagnostics HTML peuvent utiliser le cache court.
- Avant génération et avant soumission audio, ou avant animation silencieuse, vérification fraîche sous verrou : idle requis. HTTP 409 pour état connu non idle, 503 si inconnu/inaccessible/désactivé, 429 si occupé. Pas de réveil automatique, pas de retry automatique ni d'atomicité entre lecture et commande. Les appels directs aux interfaces PyNab hors Gateway ne bénéficient pas de sa gouvernance ; le pare-feu réduit ces accès.
- Nabclockd conserve son autonomie. Dérogation manuelle réservée à l'administration locale ; aucun endpoint sleep/wakeup ; en v0.9.0 la clé SSH applicative est limitée au Native Adapter. Les horaires par jour basculent à 03h00 dans la version installée.
- Musicality : les longues queues de résonance sont tronquées avec fondu d'une seconde si nécessaire, budget nominal +10 s et plafond MP3 70 s (marge de trame au plafond absolu). Pas de suppression du silence. Le rendu intermédiaire reste limité par le timeout FluidSynth.
- Validation utilisateur le 5 décembre 2026 : 92 tests unitaires, 128/128 instruments sur une composition de référence et validation auditive des fondus ; pas une preuve de toutes les compositions possibles.
- NabBlockly expose state, mode et command, pas info. Les notifications natives sont conservées en mémoire Nabd et affichées au repos uniquement ; port natif 10543 maintenu local. NabBlockly tourne en root et son HTTP LAN n'est pas authentifié : dette de sécurité préexistante.

## Extension v0.8.1 — Family Access

Recette historique : les décomptes de tests et paramètres d'époque ne constituent pas les valeurs attendues de la v0.9.0.

- ENKI_ALLOWED_SUBS : UUID Keycloak séparés par des virgules ; ENKI_ALLOWED_SUB reste accepté en mode historique. Configurer un seul paramètre non vide. Liste invalide ou ambiguë : refus de démarrage. auth_config.py mutualise la validation du superviseur et du serveur MCP.
- Chaque JWT doit toujours satisfaire signature RS256, issuer, audience, client, expiration, type Bearer, UUID autorisé et rôle enki:speak. Le sujet retourné est celui du JWT validé. Aucun élargissement des capacités physiques ou des routes publiques.
- Keycloak : offline session idle 90 jours, max limited activé, max 365 jours, access token 5 minutes, rotation avec réutilisation maximale 0. offline_access configuré en scope Default du client enki-chatgpt ; vérifier les sessions offline. Persistance du compte existant confirmée par l'utilisateur, pas de garantie annuelle côté client.
- Pour révoquer : désactiver le compte ou retirer le rôle et révoquer ses sessions offline dans Keycloak ; un JWT déjà émis peut rester valide jusqu'à expiration. Retirer également son UUID de la liste et redémarrer pour refuser les nouvelles invocations sans attendre cette expiration. Ne pas interrompre une commande déjà soumise en supposant qu'une révocation l'annule.
- Validation utilisateur : 94 tests unitaires, démarrage public avec plusieurs UUID et persistance OAuth du compte existant. Tests JWT simulés pour deux identités et refus d'un tiers ou d'un rôle absent. La recette réelle d'une seconde identité et sa révocation restent ouvertes (installation MCP indisponible sur le compte familial gratuit testé). Pas de publication ni de partage du plugin.

## Reliability — jalon 9.6

L'adaptateur natif restreint (`native/native_adapter.py`) s'exécute sur le lapin via une identité SSH dédiée ; `gateway/native_transport.py` l'invoque avec vérification stricte de la clé hôte, sans agent ni forwarding. Cet accès est distinct du SSH d'administration. Aucune modification de PyNab n'est nécessaire.

Pour l'audio sans chorégraphie, `ENKI_NATIVE_VERIFIED_AUDIO=on` exige les modes audio natif et état natif. La Gateway mesure la durée, calcule la taille et le SHA-256, puis transmet un jeton restreint à l'adaptateur. Celui-ci vérifie l'état idle avant téléchargement, impose l'origine HTTP configurée, interdit les redirections, limite le fichier à 2 Mio, contrôle taille et empreinte, puis vérifie à nouveau l'état avant lecture locale. Le répertoire RAM privé `/dev/shm/enki-audio` est en 0700, les fichiers en 0600. Un verrou commun couvre téléchargement et lecture. Une commande vérifiée achevée exige la preuve explicite d'intégrité de l'adaptateur ; les résultats incertains entraînent une conservation temporaire, sans nouvelle tentative ni repli automatique vers le streaming. Au jalon 9.6, l'audio avec chorégraphie conservait le chemin historique.

Recette du 5 décembre 2026 : 217 tests unitaires (153 Gateway/MCP, 64 natifs), rejet d'une requête invalide sur le matériel, phrase courte et poème intégral de Rimbaud entendus par l'utilisateur, statut MCP completed avec preuve d'intégrité, répertoire RAM vide après lecture. L'achèvement natif ne constitue pas une confirmation acoustique indépendante. Limites : purge des fichiers anciens après 600 secondes déclenchée par une nouvelle requête vérifiée, non périodique ; durée déclarée non mesurée indépendamment par le lapin.

## Reliability — jalon 9.7

`ENKI_NATIVE_VERIFIED_EXPRESSION=on` exige l'audio vérifié et l'animation native. La Gateway transmet taille, SHA-256 et durée mesurée du MP3 final, événements d'animation structurés et durée active via l'opération SSH restreinte `verified_expression`. L'adaptateur valide et encode indépendamment la chorégraphie, rejette une durée audio inférieure à la timeline avec stabilisation des oreilles, télécharge dans le répertoire RAM privé et vérifie l'empreinte, puis soumet un seul élément de séquence native associant audio local et MTL généré localement. Pas de MTL brut ni de chemin fourni par l'appelant. Verrou, contrôles idle, transfert borné, nettoyage et conservation en cas d'incertitude sont mutualisés avec l'audio vérifié. Aucun repli sur rejet ou incertitude. Si l'option est désactivée, l'audio chorégraphié conserve le transport historique.

La Gateway conserve la marge de padding et la synchronisation musicale, dont le décalage selon la durée mesurée de parole pour l'outro. Le mixage utilise le gain musical explicite (0,05–1) pour tous les placements ; le fond musical joue une fois. Le multiplicateur historique de 0,25 a été supprimé après échec auditif aux gains effectifs 0,0875 et 0,25, puis réussite à 1. Le limiteur final est conservé. Le gain ne représente ni le volume perçu ni une normalisation relative des pistes.

Recette des 5–6 décembre 2026 : 71 tests adaptateur natif, SHA-256 du déploiement concordant, deux requêtes d'expression invalides rejetées puis interrogation idle réussie ; 159 tests Gateway/MCP réussis à nouveau après correction du gain. L'utilisateur a confirmé parole, musique instrumentale, mixage en fond et outro relatif à la musique avec chorégraphies ; achèvement vérifié pour chaque scénario accepté. Répertoire RAM vide après la dernière expression. Le test supplémentaire de non-régression du gain explicite a ensuite réussi. Les limites du jalon 9.6 demeurent (pas de confirmation acoustique indépendante ni de mesure de durée par l'adaptateur, purge sur requête ultérieure).

## Recette de sécurité — 6 décembre 2026 (jalon 9.10.1)

La configuration de référence active les sept options natives dans `gateway/.env.example`. Les chemins historiques restent configurables explicitement, jamais comme repli automatique. PyNab reste autonome et inchangé.

**Périmètres de confiance.** L'accès public HTTPS utilise TCP 443 redirigé vers Caddy 8443 sur le Mac ; Caddy n'expose que MCP, les métadonnées de ressource et les routes nécessaires du realm Keycloak. HTTP/1.1 et HTTP/2 uniquement ; en-tête Server public supprimé. Gateway 8000, MCP 8001, Keycloak 8081, Kokoro 8880 et PostgreSQL 5432 écoutent sur loopback. L'audio LAN 8765 est restreint à l'adresse source du lapin et à des jetons aléatoires expirables. SSH utilise une clé dédiée, une vérification stricte de l'hôte et une commande forcée contrôlée par root ; le compte adaptateur n'autorise ni mot de passe, ni TTY, ni forwarding. Sa clé autorisée est limitée à l'adresse LAN du Mac. Le pare-feu Pi limite TCP 22 et 8080 à ce Mac, TCP 80 au sous-réseau IPv4 local, bloque les autres connexions TCP entrantes non sollicitées et le forwarding, et préserve loopback, connexions établies, DHCP et ICMP nécessaires. Aucune exception TCP entrante IPv6. Aucune redirection WAN vers le Pi constatée dans la configuration du routeur. Une restriction d'adresse source n'est pas une identité cryptographique.

**Stockage audio.** Sur le Mac, chaque instance Gateway crée un répertoire temporaire privé 0700 et un verrou de propriété 0600. L'audio vérifié réussi est supprimé à l'achèvement ; les jetons enregistrés expirent après 600 secondes. L'arrêt normal supprime le répertoire courant ; le registre de jetons en mémoire n'est pas restauré au redémarrage. Toutes les 60 secondes la Gateway examine les répertoires orphelins marqués : un répertoire non verrouillé, du même utilisateur, aux permissions conformes et sans entrée récente (mtime/ctime d'au moins 900 secondes) peut être supprimé. Liens symboliques et objets inattendus exclus ; les anciens répertoires non marqués ne sont pas supprimés automatiquement. Le nettoyage exige une Gateway active, un système de fichiers et une horloge fonctionnels. Le répertoire RAM du Pi possède une purge distincte après 600 secondes déclenchée par une requête ultérieure, non périodique. Aucun rejeu automatique des commandes incertaines.

**Preuves.** Revue statique ciblée, non exhaustive. Permissions, listeners et restrictions SSH effectives inspectés ; persistance du pare-feu et redémarrage indépendant du Pi vérifiés. Parole, musique et expression synchronisée confirmées physiquement après migration Python et redémarrage du Pi. Vingt tests HTTP réussis (15 routes refusées 404, trois routes de découverte/JWKS 200, jetons MCP absent et invalide 401) ; vérification indépendante sur réseau mobile de l'accès externe et des routes refusées. Après durcissement Caddy, les réponses testées conservent leurs statuts et métadonnées d'authentification sans Server ni Alt-Svc. Une sortie de processus simulée a produit un répertoire orphelin supprimé automatiquement tandis que le répertoire actif a survécu. L'utilisateur a confirmé 169 tests Gateway/MCP et 71 tests adaptateur natif (240 cumulés), dont le test du gain explicite et neuf tests du stockage temporaire.

**Risques résiduels et limites.** SEC-01 : des fichiers peuvent subsister lorsque la Gateway est arrêtée ou que la purge échoue ; les anciens répertoires non marqués exigent une inspection manuelle. SEC-02 : intégrité audio HTTP LAN vérifiée, mais sans confidentialité du transport. SEC-03 : le Pi utilise une pile obsolète Raspbian 10 Buster / Linux 5.10.103+ / Python 3.7.3 ; le pare-feu réduit l'exposition, pas les vulnérabilités logicielles. SEC-04 : interface Web PyNab non authentifiée disponible sur le LAN de confiance. SEC-05 : dépôts Buster indisponibles ou en échec de validation de signature ; aucun contournement APT non sécurisé ni migration OS. UPnP du routeur maintenu pour les équipements du foyer. Aucun scan WAN complet, audit exhaustif PyNab, audit CVE des dépendances natives/Java ni recherche de secrets dans tout l'historique Git. Les scans Python n'ont signalé aucune vulnérabilité connue sur les paquets couverts ; paquets locaux/non indexés exclus. L'achèvement natif ne prouve pas la restitution physique ; la durée déclarée n'est pas mesurée indépendamment par l'adaptateur. Changement réel d'adresse DNS, renouvellement du certificat et révocation immédiate non démontrés par cet audit.

## Recette finale v0.9.0

6 décembre 2026 : revue ciblée de résilience et d'exploitation, contrôle de santé HTTP 200, correction du contrôle des dépendances et test de non-régression associé. 170 tests Gateway/MCP et 71 tests Native Adapter réussis (241 au total). Les recettes physiques précédentes restent applicables. Tous les scénarios de panne n'ont pas été reproduits sur le matériel.
