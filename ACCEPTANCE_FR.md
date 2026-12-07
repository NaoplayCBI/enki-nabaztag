# Journal de recette

[English](ACCEPTANCE.md) | [Français](ACCEPTANCE_FR.md)

## Expression et musique, 4 et 5 décembre

Le test REST combiné a réussi ; la recette MCP complète après correction anatomique a été validée par l'utilisateur le 4 décembre 2026.

Validation sur l'installation de référence le 5 décembre 2026 : rendu de 128/128 instruments sur une composition de référence et validation auditive des fondus ; pas une preuve de toutes les compositions possibles.

## Décompte des contrôles HTTP

| Relevé | Chemins refusés (404) | Découverte / clés (200) | Authentification MCP (401) | Total |
|---|---:|---:|---:|---:|
| Revue de sécurité | 15 | 3 | 2 | 20 |
| Bascule finale v1.0.0, HTTPS depuis le Mac | 14 | 3 | 2 | 19 |

Le README et l’historique des versions citent la bascule finale. Les relevés ne précisent pas quel chemin refusé explique l’écart. Les quatre contrôles depuis un navigateur mobile ont été consignés séparément.

## Lecture native, 5 et 6 décembre 2026

### Transport audio natif vérifié

Recette sur matériel le 5 décembre 2026 : requête invalide rejetée, parole courte et longue entendues, achèvement MCP avec preuve d'intégrité et répertoire RAM vide après lecture. Limites : purge du stockage RAM après 600 secondes déclenchée par une requête ultérieure, non périodique ; durée audio déclarée non mesurée indépendamment par l'adaptateur ; pas de confirmation acoustique indépendante.

### Expression native synchronisée vérifiée

Recette sur matériel les 5–6 décembre 2026 : empreinte de l'adaptateur concordante, expressions invalides rejetées, parole, musique instrumentale, fond musical et outro synchronisé confirmés. Achèvement natif vérifié et répertoire RAM vide. Les limites du transport audio vérifié restent applicables.

## Recette de sécurité — 6 décembre 2026

La configuration de référence active les sept options natives dans `gateway/.env.example`. Les chemins historiques restent configurables explicitement, jamais comme repli automatique. PyNab reste autonome et inchangé.

**Périmètres de confiance.** L'accès public HTTPS utilise TCP 443 redirigé vers Caddy 8443 sur le Mac ; Caddy n'expose que MCP, les métadonnées de ressource et les routes nécessaires du realm Keycloak. HTTP/1.1 et HTTP/2 uniquement ; en-tête Server public supprimé. Gateway 8000, MCP 8001, Keycloak 8081, Kokoro 8880 et PostgreSQL 5432 écoutent sur loopback. L'audio LAN 8765 est restreint à l'adresse source du lapin et à des jetons aléatoires expirables. SSH utilise une clé dédiée, une vérification stricte de l'hôte et une commande forcée contrôlée par root ; le compte adaptateur n'autorise ni mot de passe, ni TTY, ni forwarding. Sa clé autorisée est limitée à l'adresse LAN du Mac. Le pare-feu Pi limite TCP 22 et 8080 à ce Mac, TCP 80 au sous-réseau IPv4 local, bloque les autres connexions TCP entrantes non sollicitées et le forwarding, et préserve loopback, connexions établies, DHCP et ICMP nécessaires. Aucune exception TCP entrante IPv6. Aucune redirection WAN vers le Pi constatée dans la configuration du routeur. Une restriction d'adresse source n'est pas une identité cryptographique.

**Stockage audio.** Sur le Mac, chaque instance Gateway crée un répertoire temporaire privé 0700 et un verrou de propriété 0600. L'audio vérifié réussi est supprimé à l'achèvement ; les jetons enregistrés expirent après 600 secondes. L'arrêt normal supprime le répertoire courant ; le registre de jetons en mémoire n'est pas restauré au redémarrage. Toutes les 60 secondes la Gateway examine les répertoires orphelins marqués : un répertoire non verrouillé, du même utilisateur, aux permissions conformes et sans entrée récente (mtime/ctime d'au moins 900 secondes) peut être supprimé. Liens symboliques et objets inattendus exclus ; les anciens répertoires non marqués ne sont pas supprimés automatiquement. Le nettoyage exige une Gateway active, un système de fichiers et une horloge fonctionnels. Le répertoire RAM du Pi possède une purge distincte après 600 secondes déclenchée par une requête ultérieure, non périodique. Aucun rejeu automatique des commandes incertaines.

**Preuves.** Revue statique ciblée, non exhaustive. Permissions, listeners et restrictions SSH effectives inspectés ; persistance du pare-feu et redémarrage indépendant du Pi vérifiés. Parole, musique et expression synchronisée confirmées physiquement après migration Python et redémarrage du Pi. Vingt tests HTTP réussis (15 routes refusées 404, trois routes de découverte/JWKS 200, jetons MCP absent et invalide 401) ; vérification indépendante sur réseau mobile de l'accès externe et des routes refusées. Après durcissement Caddy, les réponses testées conservent leurs statuts et métadonnées d'authentification sans Server ni Alt-Svc. Une sortie de processus simulée a produit un répertoire orphelin supprimé automatiquement tandis que le répertoire actif a survécu. Les tests de non-régression du gain explicite et du stockage temporaire ont réussi ; voir la recette finale ci-dessous pour le bilan automatisé de la version.

**Risques résiduels et limites.** SEC-01 : des fichiers peuvent subsister lorsque la Gateway est arrêtée ou que la purge échoue ; les anciens répertoires non marqués exigent une inspection manuelle. SEC-02 : intégrité audio HTTP LAN vérifiée, mais sans confidentialité du transport. SEC-03 : le Pi utilise une pile obsolète Raspbian 10 Buster / Linux 5.10.103+ / Python 3.7.3 ; le pare-feu réduit l'exposition, pas les vulnérabilités logicielles. SEC-04 : interface Web PyNab non authentifiée disponible sur le LAN de confiance. SEC-05 : dépôts Buster indisponibles ou en échec de validation de signature ; aucun contournement APT non sécurisé ni migration OS. UPnP du routeur maintenu pour les équipements du foyer. Aucun scan WAN complet, audit exhaustif PyNab ni audit CVE des dépendances natives/Java. L'historique Git de la distribution a fait l'objet d'une recherche de secrets distincte avant publication (voir CHANGELOG.md). Les scans Python n'ont signalé aucune vulnérabilité connue sur les paquets couverts ; paquets locaux/non indexés exclus. L'achèvement natif ne prouve pas la restitution physique ; la durée déclarée n'est pas mesurée indépendamment par l'adaptateur. Changement réel d'adresse DNS, renouvellement du certificat et révocation immédiate non démontrés par cet audit.

## Mac de référence

Environnement Mac qualifié (observé, pas des minima universels) : macOS 26.6.2, uv 0.13.10, Python 3.12.16 pour les deux environnements isolés, Caddy 2.11.9, FFmpeg 9.1, FluidSynth 2.6.3, OpenJDK 25.0.5.1, Keycloak 26.8.2, PostgreSQL 17.12.

Gateway : `uv sync --locked --managed-python --python 3.12.16`.

Le lock amont Kokoro diffère des paquets qualifiés physiquement ; ne pas le synchroniser aveuglément.

L'instantané local des paquets avant migration a été restauré via `uv pip sync` dans un environnement 3.12.16 neuf ; 134 paquets compatibles et comparaison freeze inchangée après démarrage.

L'inventaire actuel des 134 distributions distinctes est désormais versionné sous requirements/ (voir [EXTERNAL_COMPONENTS_FR.md](EXTERNAL_COMPONENTS_FR.md)), avec une recette de préparation d'un environnement neuf et un contrôle des versions en lecture seule.

Un nouveau clone et un nouvel environnement ont été reconstruits avec succès sur le Mac de référence : 134 versions conformes et uv pip check réussi. spaCy 3.8.5 est signalé comme retiré de la sélection normale pour une déclaration incorrecte de compatibilité Python 3.13 ; la référence utilise Python 3.12.16.

Cet inventaire n'est ni un lockfile avec empreintes des artefacts ni une installation sur machine vierge qualifiée.

Le contrôle distinct de synthèse réelle a réussi le 6 décembre 2026 dans l'environnement reconstruit, après téléchargement et vérification du modèle : HTTP 200, MP3 non silencieux (58 028 octets, 3,62 s à 24 kHz), traces du moteur indiquant MPS.

Voir [EXTERNAL_COMPONENTS_FR.md](EXTERNAL_COMPONENTS_FR.md) pour les preuves et limites.

Ce contrôle isolé ne qualifie pas à lui seul le démarrage réel via le superviseur ni la restitution physique ; la recette de bascule ultérieure est documentée ci-dessous.

Les empreintes du modèle, de sa configuration et de la voix locale correspondent aux références amont ; la licence accompagnant le SoundFont a été examinée.

Contrôle de compatibilité Gateway : 33 paquets.

Scans de vulnérabilités Python sur paquets installés indexés, hors paquets locaux/non indexés (Enki Gateway, Kokoro-FastAPI et en-core-web-sm).

Pas d'audit CVE exhaustif OS/natif/Java.

## Recette du transport audio vérifié

```bash
(cd gateway && uv run --locked python -m unittest discover -s tests)
(cd native && python3 -m unittest discover -s tests)
bash status.sh
```

Attendu : 178 tests Gateway/MCP et 71 tests adaptateur natif. Via l'identité SSH restreinte, soumettre une requête verified_audio invalide (jeton/empreinte invalides) : attendre rejected/invalid_request ; l'état doit rester consultable. Enki éveillé et idle, tester une parole courte et longue via MCP ; attendre completed avec « Audio integrity verified on Enki and native processing completed; not independent physical confirmation. ». Confirmer manuellement la restitution sonore. En administration, contrôler `sudo ls -la /dev/shm/enki-audio` après lecture : aucun audio résiduel. Ne jamais réessayer automatiquement un résultat unknown. Les chorégraphies combinées ne sont pas couvertes par cette recette. Ces contrôles ont réussi le 5 décembre 2026.

## Recette de l'expression synchronisée

Déployer l'adaptateur compatible verified_expression selon la procédure de déploiement audio vérifié ci-dessus, contrôler son SHA-256 et exécuter les tests natifs (71 attendus). Gateway arrêtée, vérifier le rejet d'une expression dont la durée audio déclarée est insuffisante ou dont l'animation contient un opcode brut, puis la consultation de l'état. Activer ENKI_NATIVE_VERIFIED_EXPRESSION=on dans gateway/.env avec ENKI_NATIVE_VERIFIED_AUDIO=on, ENKI_NATIVE_ANIMATION=on et leurs prérequis natifs existants. Redémarrer normalement. Exécuter les tests Gateway (170 attendus, dont le test de non-régression du gain explicite).

Via MCP, tester parole avec LED/oreilles, musique instrumentale avec musical_animation, parole sur fond musical et outro avec animation relative à la musique. Exiger l'achèvement vérifié explicite et confirmer séparément la restitution sonore et visuelle. Le volume musical est le gain d'amplitude demandé pour tout placement (0,05–1), sans réduction supplémentaire du fond. Rafraîchir la découverte des outils MCP après mise à jour de la description serveur. Contrôler que le répertoire RAM est vide après achèvement. Recette physique réussie les 5–6 décembre 2026. Le test supplémentaire du gain et la découverte actualisée ont ensuite été confirmés. Aucune modification de PyNab ni nouveau service.

## Qualification de la distribution générique

Recette de bascule du 6 décembre 2026 : le dépôt indépendant a démarré avec `bash start.sh --public` sur l'infrastructure de référence (six services actifs, DNS Updater absent). `/v1/health` a retourné `status: ok` pour les quatre composants gateway, enki, speech et music. Les 134 versions Kokoro restent conformes après démarrage. La connexion MCP distante existante a retourné idle, disponible et commandes activées, sans commande physique. La recette physique MCP distante a ensuite réussi : parole seule, musique instrumentale originale, puis parole suivie d'un final musical original synchronisé. Les trois commandes ont retourné completed avec vérification explicite d'intégrité audio ; l'utilisateur a confirmé la restitution complète, le placement de la musique, les changements de LED, les mouvements des oreilles et le retour à l'état initial. Une première requête musicale invalide a été refusée avec HTTP 422 avant le succès de la composition corrigée. Aucun rejeu automatique d'un résultat physique incertain. Après la recette physique, le répertoire `/dev/shm/enki-audio` était vide, mode 0700, propriétaire et groupe enki-adapter. Depuis le Mac sur le réseau domestique, 19/19 contrôles HTTPS avec vérification TLS activée ont réussi : 14 chemins interdits en 404 (racine, administration, realm master, documentation, endpoints REST et métriques), trois métadonnées publiques en 200 (ressource MCP, découverte OIDC et JWKS), deux requêtes MCP tools/list en 401 (sans jeton et avec jeton invalide). L'utilisateur a ensuite confirmé quatre contrôles séparés sur réseau mobile, Wi-Fi désactivé : métadonnées publiques de ressource MCP et découverte OIDC accessibles, /admin/ et /docs retournant Not found. Ce contrôle ciblé via navigateur ne constitue pas un audit exhaustif d'exposition externe.

Les trois Caddyfiles ont été adaptés avec succès le 6 décembre 2026 avec des paramètres fictifs. Deux avertissements de formatage, sans erreur de syntaxe. Pour contrôler également la structure JSON de la configuration HTTPS publique, depuis la racine :

```bash
python3 scripts/check_caddy_config.py
```

Ce contrôle a réussi le 6 décembre 2026 avec Caddy sur le Mac de référence : hôte et écoute attendus, HTTP/1.1 et HTTP/2, deux routes MCP, sept motifs de routes d'identité, destinations loopback, en-têtes transmis, administration désactivée, suppression de Server et réponse 404 par défaut. Ce contrôle statique ne lance pas Caddy et ne teste ni les requêtes réelles, ni l'authentification, ni TLS. Il est distinct des 254 tests automatisés et nécessite Caddy installé.


Les trois suites ont été exécutées séparément le 6 décembre 2026 sur macOS : 254 tests réussis. Utiliser désormais `bash test.sh` pour les reproduire sans matériel. Le script autonome a ensuite exécuté les 254 tests avec succès sur macOS ; le premier workflow GitHub Actions sous Ubuntu (commit ee1b65a) a également réussi. Le contrôle statique Caddy, le démarrage HTTPS public sans DNS Updater, l'accès MCP distant existant et la recette physique sur l'infrastructure de référence ont également réussi. Les démarrages autonomes local/OAuth seul, un audit exhaustif d'exposition externe et les opérations DNS facultatives réelles restent des vérifications distinctes ; aucune écriture DNS n'est nécessaire à la qualification. Aucun changement DNS réel n'est requis pour les tests automatisés.
