# Enki — Exploitation — v0.9.0

[English](STARTUP.md) | [Français](STARTUP_FR.md)

Référence v0.9.0 du 6 décembre 2026 : configuration native intégrale qualifiée, sept processus supervisés avec DNS, 241 tests réussis et recette physique confirmée sur l'installation de référence. La distribution générique a réussi 254 tests automatisés (dont 13 nouveaux tests de déploiement) ; son démarrage public et sa recette physique MCP distante ont réussi sur l'infrastructure de référence. Ce guide suppose un PyNab fonctionnel et des composants externes déjà installés ; ce n'est pas un installateur complet sur machines vierges. Les recettes des jalons précédents sont conservées comme historique.

## Prérequis

Mac sur le réseau domestique, Enki allumé pour les commandes physiques, adresses IPv4 LAN réservées, uv et Python 3.12 (environnement qualifié 3.12.16), FFmpeg et FFprobe, FluidSynth et SoundFont General MIDI pour la musique, Kokoro-FastAPI et ses modèles préinstallés. Sur le Pi : PyNab existant (référence v1.0.2, voir EXTERNAL_COMPONENTS.md), Nabd local sur 10543, NabWeb sur 80, SSH restreint et adaptateur natif (Python 3.7.3 qualifié). Pour OAuth : Keycloak, Java et PostgreSQL 17 installés, realm enki, utilisateur autorisé, rôle enki:speak. En mode public : client OAuth confidentiel configuré (par exemple enki-chatgpt), PKCE S256, MFA, issuer et audience publics, Caddy, DNS A et NAT TCP 443 vers 8443. Secret PostgreSQL dans le trousseau (service Enki-Keycloak-PostgreSQL, compte keycloak). ENKI_CADDY_BIND est l’adresse LAN réservée du Mac. Voir ARCHITECTURE.md.

Configuration locale dans gateway/.env (voir .env.example), clé REST dans gateway/.api-key. Ne jamais les versionner. ENKI_ALLOWED_SUBS contient les UUID autorisés séparés par des virgules ; ENKI_ALLOWED_SUB reste accepté pour une seule identité. Ne jamais configurer les deux simultanément. ENKI_HOME_GATEWAY_MAC contient la MAC de la passerelle domestique. Pour le DNS Updater facultatif, le jeton Gandi est dans le trousseau macOS (service Enki-Gandi-LiveDNS, compte enki). Aucun secret dans les arguments ou logs à partager.

Les révisions et empreintes des composants externes de référence sont consignées dans [EXTERNAL_COMPONENTS.md](EXTERNAL_COMPONENTS.md). Consulter ce document avant de préparer Kokoro ou la banque de sons ; le lockfile amont Kokoro n'est pas une reproduction qualifiée de l'environnement de référence.

## Préparer la configuration locale

Copier `gateway/.env.example` vers `gateway/.env` uniquement si ce fichier n'existe pas. Remplacer ENKI_URL et AUDIO_URL par les origines HTTP à IPv4 privées réservées du Pi (8080) et du Mac (8765) ; NabWeb est interrogé sur 80 à partir de l'hôte ENKI_URL. Les sept flags natifs sont actifs dans le modèle, à off par défaut dans le code en l'absence de configuration. Installer le Native Adapter avant démarrage (voir sa section dédiée). Créer une clé REST aléatoire dans gateway/.api-key avec permissions 0600, sans écraser une clé existante ; protéger aussi .env en 0600. Depuis gateway, exécuter `uv sync --locked --managed-python --python 3.12.16` pour préparer l'environnement qualifié. Conserver Kokoro-FastAPI et son environnement séparés ; le script de démarrage externe doit être disponible. Pour la musique, installer la SoundFont indiquée plus bas. Le mode public exige la configuration explicite d'un domaine et d'un client OAuth ; Gandi n'est pas requis (voir Exploitation publique).

## Démarrage

Les scripts de lancement utilisent uv dans l'environnement Gateway ; ils ne constituent pas une garantie de verrouillage des dépendances. Préparer l'environnement avec uv sync --locked, puis vérifier git status après démarrage. Pour le serveur audio vérifié, l'origine configurée dans /opt/enki-adapter/audio-origin doit correspondre exactement à AUDIO_URL.

Depuis la racine du dépôt :

| Commande | Services |
|---|---|
| `bash start.sh` | Kokoro et Gateway |
| `bash start.sh --oauth` | + PostgreSQL, Keycloak production et MCP HTTP |
| `bash start.sh --oauth --dns` | + DNS Updater, lecture seule |
| `bash start.sh --oauth --dns-apply` | + DNS Updater, écriture conditionnelle |
| `bash start.sh --public` | Six services : OAuth + Caddy HTTPS, sans DNS Updater |
| `bash start.sh --public --dns` | Sept services, DNS Gandi en lecture seule |
| `bash start.sh --public --dns-apply` | Sept services, écriture DNS Gandi conditionnelle |

Les options DNS sont exclusives. Le démarrage reste volontaire. Le superviseur attend les réponses HTTP de Kokoro, Gateway et, si demandé, Keycloak et MCP ; le DNS Updater est un processus de surveillance sans test de disponibilité bloquant. Il refuse un deuxième superviseur. L'état ready ne garantit ni la lecture physique ni le succès DNS, ni la disponibilité HTTPS ou du certificat.

Le superviseur isole l'environnement Python Kokoro de celui de Gateway et définit API_LOG_LEVEL=WARNING, HF_HUB_OFFLINE=1 et HF_HUB_DISABLE_TELEMETRY=1 pour Kokoro. Les modèles doivent être présents. Une mise à jour des modèles doit être une opération volontaire, avec contrôle d'intégrité et de provenance ; ne pas modifier les empreintes pour faire disparaître un avertissement. Le mode Hub hors ligne n'interdit pas tout trafic sortant.

## État et arrêt

Dans un autre terminal :

```bash
cd ~/enki-nabaztag
bash status.sh
bash stop.sh
```

Le statut indique les processus, pas leur santé continue. Ctrl+C dans le terminal du superviseur arrête aussi les services. Le superviseur envoie SIGTERM puis SIGKILL aux groupes de processus restants après le délai d'arrêt. PostgreSQL est arrêté proprement après ses dépendants (SIGINT). Inspector est indépendant.

Vérifier après l'arrêt :

```bash
lsof -nP -iTCP:8000 -iTCP:8001 -iTCP:8081 -iTCP:8880 -iTCP:8765 -iTCP:5432 -iTCP:8443 -sTCP:LISTEN
```

Aucun listener Enki ne doit subsister. Identifier tout processus résiduel avant de l'arrêter.

## Tests et mise à jour du code

Depuis la racine, sans arrêter Enki ni créer de configuration locale :

```bash
bash test.sh
# Option : bash test.sh -v
```

Le script vérifie le lockfile, utilise l'environnement uv de la Gateway et copie uniquement les fichiers Python dans un répertoire temporaire privé. Il fournit une clé REST fictive et des adresses réservées aux exemples, sans charger .env, la clé réelle ou les variables Enki héritées. Les modes natifs sont désactivés dans cet environnement de test ; les tests dédiés les simulent. Aucun service de production n'est démarré ; les tests HTTP isolés utilisent des ports éphémères sur loopback. La copie temporaire est supprimée en fin de traitement normal, même en cas d'échec des tests.

La recette automatisée du 6 décembre 2026 compte 170 tests Gateway/MCP, 71 natifs et 13 de configuration/DNS, soit 254 réussis. Tous les tests doivent passer avant un tag. Les mises à jour de l'installation en exploitation restent distinctes : arrêter les services concernés avant de changer leur code ou configuration ; vérifier le dépôt, récupérer les modifications et préparer les dépendances avec uv sync --locked. Ne pas modifier le lockfile sans examiner son diff.

## Test MCP

Pour reproduire le test historique local, utiliser une configuration OAuth locale distincte (issuer, audience, client et frontend URL adaptés). Ne pas modifier la configuration publique en exploitation. En mode HTTP local, démarrer avec --oauth. Lancer Inspector séparément :

```bash
npx -y @modelcontextprotocol/inspector@latest
```

Transport Streamable HTTP, URL http://127.0.0.1:8001/mcp, client OAuth enki-inspector (public, sans secret), scope openid, redirect local http://127.0.0.1:6274/oauth/callback. Utiliser l'utilisateur dédié, non l'administrateur Keycloak. Effacer l'état OAuth d'Inspector et réauthentifier si nécessaire. Ne jamais partager les jetons.

Vérifier la découverte des sept outils : enki_get_state (lecture seule), enki_speak (phrase courte puis texte de plus de 1 000 caractères, au plus 2 000), enki_set_leds, enki_move_ears, enki_animate, enki_play_music (composition originale avec ou sans chorégraphie), enki_express (parole et musique et/ou animation). Ne lancer les commandes physiques qu'à la demande, Enki éveillé et idle, en respectant le verrou et le délai de fréquence. Gauche/droite sont celles d'Enki lui-même. Vérifier la fin d'animation et le retour au repos. Tester les refus d'authentification avec les procédures locales de test. Vérifier la parole réelle.

En mode stdio, démarrer seulement les services nécessaires ; le client MCP lance son propre processus : `uv --directory /chemin/vers/enki-nabaztag/gateway run --locked python mcp_server.py`. Ce mode local ne passe pas par OAuth.

## Test REST

Swagger : http://127.0.0.1:8000/docs (Authorize avec la clé locale). Ne pas publier de capture contenant la clé.

- completed : achèvement natif corrélé ; pour l'audio vérifié, le détail atteste aussi la vérification d'intégrité. Pas de confirmation physique indépendante.
- submitted : réponse positive du chemin NabBlockly historique, pas de confirmation physique.
- rejected, failed, canceled, expired : résultats d'exécution natifs, pas d'outil d'annulation exposé.
- unknown : la commande a pu être exécutée ; ne pas réessayer automatiquement.
- HTTP 502 avec détail failed : échec identifié avant envoi possible.
- HTTP 409 : état connu non idle ; HTTP 429 : concurrence ou limitation de fréquence ; HTTP 503 : désactivation, état inconnu ou inaccessible.

Les six endpoints physiques POST sont /v1/speech, /v1/leds, /v1/ears, /v1/animate, /v1/music et /v1/express. GET /v1/state et /v1/diagnostics sont authentifiés ; /v1/live et /v1/health sont locaux sans clé. Le health check peut répondre HTTP 200 avec status degraded. Tester aussi validation 422, verrou 429 et désactivation 503. Les autres erreurs HTTP (authentification et validation notamment) gardent leur sens. Le MCP transforme les réponses REST non-200 en erreurs génériques ; certaines erreurs de transport et de décodage deviennent unknown (parfois sans message_id). Toutes les formes de réponses invalides ne sont pas couvertes.

## DNS Updater (Gandi, facultatif)

Configurer ENKI_DNS_ZONE et ENKI_DNS_RECORD (zone et nom relatif non-apex) dans gateway/.env. Ils doivent désigner un enregistrement A existant à valeur unique ; si ENKI_PUBLIC_HOST est défini, les deux noms doivent correspondre. ENKI_HOME_GATEWAY_MAC et le jeton du trousseau sont requis. Ne lancer ce service que si le fournisseur Gandi est utilisé.

Le mode autonome ne doit pas tourner en parallèle du watcher supervisé. Depuis gateway/ :

```bash
uv run --locked python ../scripts/dns_updater.py
```

Lecture seule. Pour vérifier le refus d'une passerelle inconnue, même en mode écriture :

```bash
ENKI_HOME_GATEWAY_MAC=00:00:00:00:00:00 uv run --locked python ../scripts/dns_updater.py --apply
```

Attendu : DNS skipped. Sur le réseau reconnu, --apply autorise une écriture uniquement si l'IPv4 publique diffère. --watch répète toutes les 300 secondes. Le script conserve le TTL et vérifie la réponse Gandi après écriture. L'écriture effective lors d'un vrai changement IP n'a pas encore été validée. Ne pas provoquer artificiellement un changement DNS. La MAC et les routes ne constituent pas une authentification cryptographique et ne détectent pas tous les VPN. Le statut du processus ne suffit pas : lire les messages DNS.

## Désactivation locale

```bash
touch ~/enki-nabaztag/gateway/.speech-disabled
```

Bloque les nouvelles commandes et les nouveaux téléchargements audio. Ne garantit pas l'interruption d'une lecture en cours. Réactivation volontaire : `rm ~/enki-nabaztag/gateway/.speech-disabled`.

Fichiers audio privés, IP source Enki et jeton aléatoire valable 600 s, purge automatique en fonctionnement normal. Une commande à la fois ; après un résultat natif certain, délai de cinq secondes. Si résultat incertain, réservation conservatrice supplémentaire (voir les timeouts dans l'architecture). En mode historique, réservation de la durée nominale au minimum. Un arrêt brutal peut laisser des fichiers temporaires ; les répertoires marqués orphelins sont purgés par la Gateway active selon la procédure ci-dessous.

## Dépannage

- Kokoro : vérifier modèles présents et port 8880 ; les exceptions peuvent contenir des données sensibles, ne pas partager les logs sans vérification.
- Gateway : port 8000, configuration locale et serveur audio intégré sur 8765. Ne pas lancer un serveur audio historique en parallèle.
- OAuth : port 8081, MCP 8001, issuer, audience, client, sujet et rôle ; les jetons déjà émis peuvent rester valides jusqu'à expiration.
- Parole/musique : vérifier /v1/health, état idle, adresse audio et origine root du Pi, clé SSH/known_hosts, espace RAM, FFprobe, FluidSynth et SoundFont. En mode audio vérifié, le timeout d'invocation SSH vaut durée audio +70 s, hors attente du verrou ; le mode NabBlockly historique utilise durée nominale +30 s en lecture. Ne jamais retenter automatiquement unknown.
- DNS : vérifier réseau domestique, MAC locale, routes et trousseau, sans divulguer les identifiants.

## Exploitation publique

**Configuration du domaine.** Renseigner les valeurs ci-dessous dans gateway/.env, en remplaçant le domaine d'exemple par un domaine contrôlé et son adresse A publique. Configurer le realm enki de Keycloak (URL frontend publique), le client confidentiel, l'audience, les redirections autorisées et MFA en conséquence. Le superviseur vérifie la cohérence des URL et transmet le nom à Caddy. Le mode --public seul n'utilise ni Gandi ni ipify.

```dotenv
ENKI_PUBLIC_HOST=enki.example.net
ENKI_OAUTH_ISSUER=https://enki.example.net/realms/enki
ENKI_MCP_RESOURCE=https://enki.example.net/mcp
ENKI_OAUTH_AUDIENCE=https://enki.example.net/mcp
ENKI_OAUTH_CLIENT=enki-chatgpt
# Renseigner les valeurs réelles localement :
ENKI_CADDY_BIND=
ENKI_HOME_GATEWAY_MAC=
# Uniquement pour --dns / --dns-apply :
# ENKI_DNS_ZONE=example.net
# ENKI_DNS_RECORD=enki
```

Le nom public doit être un nom DNS ASCII sans port, chemin ni wildcard ; les valeurs OAuth doivent correspondre exactement. Caddy écoute uniquement sur l'IPv4 LAN réservée du Mac ; HTTP/1.1 et HTTP/2, sans HTTP/3, avec suppression de Server. Contrôler les métadonnées OIDC publiques avant connexion du client. Ne pas exposer les interfaces d'administration. Sans DNS Updater, la vérification du réseau repose sur la route physique, la MAC de la passerelle et l'adresse locale réservée ; les vérifications de routes Gandi/ipify restent réservées aux opérations DNS.

Le routeur domestique redirige uniquement TCP 443 vers 8443 du Mac réservé. Caddy utilise TLS-ALPN-01 et renouvelle automatiquement le certificat lorsque le service et le réseau sont disponibles. Ne pas ouvrir 80 ni les ports internes. Le superviseur vérifie le réseau domestique avant et pendant le mode public ; ce contrôle n'est pas une garantie cryptographique. En cas d'incident, désactiver la règle NAT et arrêter le superviseur. Ne pas laisser un autre service écouter sur 8443 lorsque la règle NAT est active.

ChatGPT : serveur MCP HTTPS public, OAuth client préenregistré enki-chatgpt, client_secret_post, callback exacte https://chatgpt.com/connector_platform_oauth_redirect, scope openid à l'origine, puis offline_access par défaut côté Keycloak comme indiqué dans Family Access ; OIDC additionnel désactivé dans la configuration testée. Ne pas publier ni partager le plugin. Actualiser les outils après modification MCP. Le client compose les messages et transmet le texte, une composition musicale originale et/ou une chronologie LED/oreilles selon l'outil ; aucun fichier externe arbitraire. Pas de microphone ajouté. Vérifier depuis un réseau externe les métadonnées MCP/OIDC (200), MCP anonyme (401), administration et API internes (404). Tester la lecture littérale, reformulation, destinataire, absence d'invocation non sollicitée. Ne jamais retenter automatiquement un résultat unknown.

Les tests externes réalisés ne constituent pas un audit exhaustif. Le renouvellement réel du certificat et une écriture DNS lors d'un changement d'IP restent à tester.

Voir [ARCHITECTURE_FR.md](ARCHITECTURE_FR.md).

## Prérequis et recette Musicality (v0.7.0)

Recette historique conservée ; utiliser les cibles de tests et la configuration v0.9.0 pour une installation actuelle.

Installer FluidSynth avec brew install fluid-synth. Placer FluidR3_GM.sf2 et sa licence dans music/soundfonts/ à la racine du dépôt (hors Git). Vérifier fluidsynth --version. FFmpeg et FFprobe restent requis. Aucun nouveau service à démarrer. Depuis gateway, exécuter uv run --locked python -m unittest discover -s tests -v. Redémarrer avec le mode habituel (bash stop.sh puis bash start.sh --public, ou --public --dns / --public --dns-apply si souhaité). Dans Swagger local, tester /v1/music puis /v1/express avec music (intro/background/outro) et musical_animation. Vérifier les refus 401 sans clé et 422 pour une composition invalide, les limites d'oreilles, et l'absence de régression de la parole. Rafraîchir les outils du plugin Enki dans ChatGPT et vérifier la découverte des sept outils en v0.9.0 (six au jalon Musicality), puis tester une composition originale et une expression musicale distante. Ne pas relancer automatiquement une commande au statut unknown.

## Recette Presence (v0.8.0)

Recette historique conservée ; utiliser les cibles de tests et la configuration v0.9.0 pour une installation actuelle.

Le superviseur utilise /v1/live pour le démarrage Gateway ; /v1/health vérifie les dépendances sans bloquer le démarrage en cas de lapin indisponible. Consulter séparément les quatre endpoints depuis le Mac :

```bash
curl -sS --max-time 15 http://127.0.0.1:8000/v1/live
curl -sS --max-time 30 http://127.0.0.1:8000/v1/health
curl -sS --max-time 30 http://127.0.0.1:8000/v1/state -H "Authorization: Bearer $(cat gateway/.api-key)"
curl -sS --max-time 15 http://127.0.0.1:8000/v1/diagnostics -H "Authorization: Bearer $(cat gateway/.api-key)"
```

Actualiser le plugin si nécessaire pour découvrir sept outils dont enki_get_state. Tester idle et asleep : les commandes physiques sont refusées hors idle (409) ou si état inconnu (503). La consultation reste possible. Ne pas réessayer automatiquement.

### Développement nocturne

Conserver nabclockd actif en exploitation. Pour un essai local volontaire, un clic physique peut déclencher une dérogation native de réveil ; le code installé utilise sleep_wakeup_override et l'efface lorsque l'horaire rejoint l'état demandé. Pour des tests natifs isolés, l'administrateur peut temporairement arrêter nabclockd par SSH, tester wakeup via nc localhost 10543, puis rétablir le service et les horaires habituels. Ne pas laisser le service arrêté en exploitation. Les horaires personnalisés avant 03h00 utilisent le jour précédent. SSH administration par clé distincte ; clé applicative restreinte au Native Adapter en v0.9.0, sans opération de réveil/sommeil ni port Nabd exposé. Attention : les commandes de test peuvent produire du son, même de nuit.

### Tests

```bash
cd gateway
uv run --locked python -m unittest discover -s tests -v
uv run --locked python ../scripts/test_music_instruments.py
```

Le second test est optionnel, silencieux, nécessite la SoundFont locale, FluidSynth, FFmpeg et FFprobe ; il retourne un code non nul en cas d'échec. Validation utilisateur : 92/92 tests unitaires et 128/128 instruments le 5 décembre 2026. Vérifier également l'état du superviseur et les refus physiques pendant le sommeil.

## Recette Family Access (v0.8.1)

Recette historique conservée ; utiliser les cibles de tests et la configuration v0.9.0 pour une installation actuelle.

Dans le realm enki, configurer Offline Session Idle à 90 jours, Offline Session Max Limited activé et Offline Session Max à 365 jours. Conserver Access Token Lifespan à 5 minutes, Revoke Refresh Token activé et Refresh Token Max Reuse à 0. Dans le client enki-chatgpt, configurer offline_access en Default et vérifier les rôles effectifs des utilisateurs (offline_access et enki:speak). Ne pas modifier le realm master. Vérifier la session offline après reconnexion.

Créer les comptes familiaux sans rôle d'administration. Récupérer leurs UUID depuis Users > Details. Dans gateway/.env, remplacer ENKI_ALLOWED_SUB par ENKI_ALLOWED_SUBS (liste séparée par des virgules, sans chevrons). Garder les UUID et secrets hors Git. Redémarrer avec bash stop.sh puis bash start.sh --public. Depuis gateway, exécuter uv run --locked python -m unittest discover -s tests -v (94 tests réussis au jalon historique ; 170 en v0.9.0).

Révocation : retirer le rôle et révoquer les sessions du seul utilisateur concerné dans Keycloak. Pour un blocage des nouvelles invocations sans attendre l'expiration du JWT, retirer aussi son UUID du .env puis redémarrer. Préserver au moins une identité autorisée. Tester indépendamment le compte principal et le second compte ; ne pas confondre connexion SSO automatique avec connexion d'une seconde identité. Utiliser une session navigateur distincte si nécessaire.

État de recette : 94 tests et démarrage public confirmés par l'utilisateur, renouvellement et redémarrage validés pour le compte existant. Seconde identité et révocation réelle non validées à ce stade : le compte familial gratuit ne dispose pas du parcours d'installation MCP personnalisé. Ne pas présenter ces tests comme réussis.

## Native Adapter — installation initiale et retrait

Procédure de provisionnement manuel à partir de la configuration qualifiée ; elle n'a pas été rejouée intégralement sur un Pi vierge. La clé applicative non chiffrée permet BatchMode sans interaction : elle est distincte de la clé admin, strictement limitée et doit rester privée. Conserver une session SSH administrateur indépendante et une sauvegarde de sshd_config. Arrêter la Gateway, vérifier Enki au repos et utiliser les adresses IPv4 réservées. Ne pas exposer TCP 22 ou 10543 sur Internet.

1. Sur le Mac, créer une clé dédiée (ne pas écraser une clé existante) : `ssh-keygen -t ed25519 -f ~/.ssh/enki_adapter_ed25519 -N ''`. Protéger la clé privée en 0600. Vérifier la clé hôte du Pi par un canal administrateur de confiance avant de l'inscrire dans known_hosts ; ne jamais désactiver StrictHostKeyChecking.
2. Sur le Pi, créer le compte système `enki-adapter` (sans mot de passe utilisable, shell /bin/sh, home /var/lib/enki-adapter) et son groupe dédié. Sur Debian/Buster, pour un compte neuf uniquement : `sudo adduser --system --group --no-create-home --home /var/lib/enki-adapter --shell /bin/sh enki-adapter`, puis `sudo passwd -l enki-adapter`. Créer les répertoires sous root avec `sudo install -d -o root -g root -m 755 /var/lib/enki-adapter /var/lib/enki-adapter/.ssh /opt/enki-adapter` ; vérifier le propriétaire de tout répertoire préexistant. Vérifier l'absence de compte ou configuration existants avant création.
3. Copier via SSH administrateur le script versionné dans /opt/enki-adapter/native_adapter.py, root:root 0644. Compiler avec `python3 -m py_compile` sous root et comparer SHA-256 local/distant. Créer /opt/enki-adapter/audio-origin, root:root 0644, contenant uniquement `http://MAC_LAN_IP:8765` (remplacer le placeholder).
4. Inscrire la clé publique dédiée dans /var/lib/enki-adapter/.ssh/authorized_keys (root:root 0644) avec les options ci-dessous. Ajouter le bloc Match à la fin de sshd_config ou dans un fichier inclus compatible avec la version installée ; préserver les réglages administrateur.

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

5. Remplacer MAC_LAN_IP et PUBLIC_KEY par les valeurs réelles. Valider `sudo sshd -t` et inspecter `sudo sshd -T -C user=enki-adapter,host=nabaztag,addr=MAC_LAN_IP` (adresse remplacée). Recharger SSH (`sudo systemctl reload ssh` sur Buster) seulement si la syntaxe est valide, conserver la session admin et tester une seconde connexion admin. Vérifier que l'accès adaptateur ne donne aucun shell ni forwarding.
6. Créer le répertoire RAM et tmpfiles suivant la recette 9.6 ci-dessous. Remplacer PI_LAN_IP par l'adresse réservée du Pi. Depuis le Mac, tester uniquement l'état :

```bash
printf '%s\n' '{"operation":"state"}' | ssh -F /dev/null -T \
  -o BatchMode=yes -o IdentitiesOnly=yes -o IdentityAgent=none \
  -o StrictHostKeyChecking=yes -o GlobalKnownHostsFile=/dev/null \
  -o UserKnownHostsFile="$HOME/.ssh/known_hosts" \
  -o ClearAllForwardings=yes -o ConnectTimeout=3 \
  -i ~/.ssh/enki_adapter_ed25519 enki-adapter@PI_LAN_IP
```

7. Configurer les sept flags natifs selon gateway/.env.example, démarrer et suivre la recette vérifiée 9.6/9.7. Appliquer le pare-feu décrit plus loin en suivant les précautions de restauration. Attendre la fin de toute commande native avant de remplacer le script (le verrou porte sur son inode). Aucun repli automatique en cas d'échec.

**Retrait :** arrêter la Gateway et attendre la fin de toute commande native. Révoquer la clé dédiée dans authorized_keys, supprimer uniquement le bloc Match ajouté après sauvegarde, valider sshd -t et recharger en gardant un accès administrateur. Retirer les fichiers de l'adaptateur et la règle tmpfiles uniquement après inspection des fichiers RAM et vérification qu'aucun processus ne les utilise ; supprimer le compte/groupe dédiés s'ils ne servent à rien d'autre. Retirer la clé locale dédiée et ses références de configuration après sauvegarde si nécessaire. Conserver le pare-feu protecteur sauf restauration explicitement décidée. Ne pas supprimer ni modifier PyNab. Le transport historique nécessite une reconfiguration volontaire des flags et une recette distincte.

## Reliability — recette audio vérifiée

Pour un adaptateur restreint déjà provisionné, créer son répertoire RAM sur le lapin en tant qu'administrateur :

```bash
sudo install -d -o enki-adapter -g enki-adapter -m 700 /dev/shm/enki-audio
echo 'd /dev/shm/enki-audio 0700 enki-adapter enki-adapter -' | sudo tee /etc/tmpfiles.d/enki-audio.conf
sudo systemd-tmpfiles --create /etc/tmpfiles.d/enki-audio.conf
```

Déployer l'adaptateur versionné vers `/opt/enki-adapter/native_adapter.py`, propriétaire root, mode 0644, via la connexion d'administration distincte, lorsque le lapin est au repos. Comparer les SHA-256 local et distant. Conserver adresses domestiques, clés SSH et secrets hors Git. Pour le provisionnement SSH initial, utiliser la section Native Adapter précédente. Arrêter la Gateway et attendre la fin de toute commande native avant une mise à jour du script.

Dans gateway/.env, configurer ENKI_NATIVE_STATE, ENKI_NATIVE_AUDIO et ENKI_NATIVE_VERIFIED_AUDIO à on (une définition de chaque). Redémarrer dans le mode d'exploitation habituel. Depuis la racine du dépôt :

```bash
(cd gateway && uv run --locked python -m unittest discover -s tests)
(cd native && python3 -m unittest discover -s tests)
bash status.sh
```

En v0.9.0 : 170 + 71 tests ; au jalon 9.6 : 153 + 64. Via l'identité SSH restreinte, soumettre une requête verified_audio invalide (jeton/empreinte invalides) : attendre rejected/invalid_request ; l'état doit rester consultable. Enki éveillé et idle, tester une parole courte et longue via MCP ; attendre completed avec « Audio integrity verified on Enki and native processing completed; not independent physical confirmation. ». Confirmer manuellement la restitution sonore. En administration, contrôler `sudo ls -la /dev/shm/enki-audio` après lecture : aucun audio résiduel. Ne jamais réessayer automatiquement un résultat unknown. Les chorégraphies combinées ne sont pas couvertes par cette recette. Ces contrôles ont réussi le 5 décembre 2026.

## Reliability — recette expression vérifiée (jalon 9.7)

Déployer l'adaptateur compatible verified_expression selon la procédure 9.6, contrôler son SHA-256 et exécuter les tests natifs (71 à ce jalon). Gateway arrêtée, vérifier le rejet d'une expression dont la durée audio déclarée est insuffisante ou dont l'animation contient un opcode brut, puis la consultation de l'état. Activer ENKI_NATIVE_VERIFIED_EXPRESSION=on dans gateway/.env avec ENKI_NATIVE_VERIFIED_AUDIO=on, ENKI_NATIVE_ANIMATION=on et leurs prérequis natifs existants. Redémarrer normalement. Exécuter les tests Gateway (170 attendus en v0.9.0 ; 160 réussis au jalon 9.7 dont le test du gain explicite).

Via MCP, tester parole avec LED/oreilles, musique instrumentale avec musical_animation, parole sur fond musical et outro avec animation relative à la musique. Exiger l'achèvement vérifié explicite et confirmer séparément la restitution sonore et visuelle. Le volume musical est le gain d'amplitude demandé pour tout placement (0,05–1), sans réduction supplémentaire du fond. Rafraîchir la découverte des outils MCP après mise à jour de la description serveur. Contrôler que le répertoire RAM est vide après achèvement. Recette physique réussie les 5–6 décembre 2026. Le test supplémentaire du gain et la découverte actualisée ont ensuite été confirmés. Aucune modification de PyNab ni nouveau service.

## Exploitation sécurisée — configuration qualifiée (6 décembre 2026)

Utiliser `gateway/.env.example` avec les adresses LAN réservées réelles et les sept options natives actives. Installer d'abord l'adaptateur restreint ; configurer localement clé SSH et known_hosts. Conserver `.env`, `.api-key`, clé privée et known_hosts en 0600, répertoire runtime en 0700. Ne pas versionner paramètres domestiques ni secrets. Répertoire adaptateur contrôlé par root ; compte dédié à mot de passe verrouillé, authorized_keys contrôlé par root avec restriction d'adresse source, restrict et commande forcée `/usr/bin/python3 -I /opt/enki-adapter/native_adapter.py`. Configuration sshd effective sans authentification par mot de passe/clavier interactif, TTY, user rc ni forwarding. Répertoire RAM recréé par tmpfiles en 0700 avec propriétaire adaptateur.

Environnement Mac qualifié (observé, pas des minima universels) : macOS 26.6.2, uv 0.13.10, Python 3.12.16 pour les deux environnements isolés, Caddy 2.11.9, FFmpeg 9.1, FluidSynth 2.6.3, OpenJDK 25.0.5.1, Keycloak 26.8.2, PostgreSQL 17.12. Gateway : `uv sync --locked --managed-python --python 3.12.16`. Le lock amont Kokoro diffère des paquets qualifiés physiquement ; ne pas le synchroniser aveuglément. L'instantané local avant migration `~/kokoro-py3128-packages.txt` a été restauré via `uv pip sync` dans un environnement 3.12.16 neuf ; 134 paquets compatibles et comparaison freeze inchangée après démarrage. L'inventaire actuel des 134 distributions distinctes est désormais versionné sous requirements/ (voir [EXTERNAL_COMPONENTS.md](EXTERNAL_COMPONENTS.md)), avec une recette de préparation d'un environnement neuf et un contrôle des versions en lecture seule. Un nouveau clone et un nouvel environnement ont été reconstruits avec succès sur le Mac de référence : 134 versions conformes et uv pip check réussi. spaCy 3.8.5 est signalé comme retiré de la sélection normale pour une déclaration incorrecte de compatibilité Python 3.13 ; la référence utilise Python 3.12.16. Cet inventaire n'est ni un lockfile avec empreintes des artefacts ni une installation sur machine vierge qualifiée. Le contrôle distinct de synthèse réelle a réussi le 6 décembre 2026 dans l'environnement reconstruit, après téléchargement et vérification du modèle : HTTP 200, MP3 non silencieux (58 028 octets, 3,62 s à 24 kHz), traces du moteur indiquant MPS. Voir EXTERNAL_COMPONENTS.md pour les preuves et limites. Ce contrôle isolé ne qualifie pas à lui seul le démarrage réel via le superviseur ni la restitution physique ; la recette de bascule ultérieure est documentée ci-dessous. Les empreintes du modèle, de sa configuration et de la voix locale correspondent aux références amont ; la licence accompagnant le SoundFont a été examinée. Contrôle de compatibilité Gateway : 33 paquets. Scans de vulnérabilités Python sur paquets installés indexés, hors paquets locaux/non indexés (Enki Gateway, Kokoro-FastAPI et en-core-web-sm). Pas d'audit CVE exhaustif OS/natif/Java.

### Installation et restauration du pare-feu Raspberry Pi

Procédure de déploiement, non installateur automatique. Qualifiée sur Pi Zero W / Buster avec iptables 1.8.2 nf_tables. Ne pas écraser aveuglément un pare-feu existant. Examiner règles et services, utiliser une session administrateur depuis le Mac réservé, conserver si possible un accès console, sauvegarder une seule fois les deux jeux de règles avant changement. Ne pas écraser la sauvegarde initiale lors d'une exécution ultérieure. Remplacer les placeholders IPv4 par l'adresse Mac et le sous-réseau réels ; adapter wlan0 si nécessaire. Aucun port Pi ne doit être redirigé depuis le WAN. Préserver l'interface PyNab sur le sous-réseau IPv4 local.

```bash
sudo install -d -m 700 /root/enki-firewall-backup /etc/enki-firewall
sudo sh -c 'umask 077; set -C; iptables-save > /root/enki-firewall-backup/ipv4.rules'
sudo sh -c 'umask 077; set -C; ip6tables-save > /root/enki-firewall-backup/ipv6.rules'
```

Si une sauvegarde existe ou une commande échoue, ne pas continuer avant d'avoir vérifié les deux sauvegardes. Les redirections avec noclobber évitent d'écraser les fichiers existants.

Enregistrer les règles IPv4 et IPv6 suivantes sous root dans /etc/enki-firewall/ipv4.rules et ipv6.rules, et l'unité systemd ci-dessous dans /etc/systemd/system/enki-firewall.service.

```text
# Modele IPv4 : remplacer MAC_LAN_IP et LAN_CIDR avant usage.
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

Créer /etc/enki-firewall/rollback.sh sous root :

```sh
#!/bin/sh
set -e
/usr/sbin/iptables-restore < /root/enki-firewall-backup/ipv4.rules
/usr/sbin/ip6tables-restore < /root/enki-firewall-backup/ipv6.rules
```

Tester les deux jeux de règles et programmer la restauration automatique avant toute application :

```bash
sudo chmod 600 /etc/enki-firewall/ipv4.rules /etc/enki-firewall/ipv6.rules
sudo chmod 700 /etc/enki-firewall/rollback.sh
sudo sh -c 'iptables-restore --test < /etc/enki-firewall/ipv4.rules'
sudo sh -c 'ip6tables-restore --test < /etc/enki-firewall/ipv6.rules'
sudo systemd-run --unit=enki-firewall-rollback --on-active=15min /etc/enki-firewall/rollback.sh
```

Vérifier que le timer est actif avant d'appliquer les règles ; si une commande précédente a échoué, s'arrêter. Ne pas appliquer si la restauration automatique n'est pas programmée.

```bash
sudo systemctl is-active enki-firewall-rollback.timer && \
  sudo sh -c 'iptables-restore < /etc/enki-firewall/ipv4.rules' && \
  sudo sh -c 'ip6tables-restore < /etc/enki-firewall/ipv6.rules'
```

Depuis une nouvelle session SSH du Mac, vérifier les ports 22, 80 et 8080 ; vérifier le blocage de 4369, du natif 10543, de la base et des autres ports internes. Depuis un autre appareil LAN, vérifier l'interface Web sur 80 et le blocage de 8080. Vérifier le blocage SSH entrant IPv6. Vérifier PyNab et une commande Enki explicitement demandée. Seulement après ces contrôles, activer la persistance et annuler la restauration :

```bash
sudo systemd-analyze verify /etc/systemd/system/enki-firewall.service
sudo systemctl daemon-reload
sudo systemctl enable --now enki-firewall.service
sudo systemctl status enki-firewall.service
```

Vérifier que les deux commandes ExecStart ont réussi et que les règles sont actives avant d'annuler la restauration.

```bash
sudo systemctl stop enki-firewall-rollback.timer
```

Redémarrer le Pi puis vérifier service enabled et active (exited), politiques de filtrage et permissions RAM, nouvelle connexion SSH, ports bloqués et expression physique après réveil si sommeil programmé. Pour restaurer la politique précédente, désactiver la persistance avant de restaurer les deux jeux sauvegardés (cela peut rouvrir des ports non sécurisés ; conserver le Pi isolé du WAN) :

```bash
sudo systemctl disable --now enki-firewall.service
sudo /etc/enki-firewall/rollback.sh
```


### Contrôles du stockage audio et de l'accès public

Sur le Mac, examiner uniquement les métadonnées des répertoires : `find "${TMPDIR:-/tmp}" -maxdepth 1 -type d -name 'enki-private-*' -exec ls -lad {} \;`. Répertoire actif en 0700 et .owner.lock en 0600. Après arrêt normal il disparaît. Un orphelin du protocole marqué devient éligible lorsque toutes ses entrées datent d'au moins 900 secondes et est vérifié toutes les 60 secondes si la Gateway fonctionne. Examiner les anciens répertoires non marqués uniquement lorsque toutes les instances Gateway concernées sont arrêtées ; utiliser rmdir pour les répertoires vides, jamais de suppression récursive large. Ne pas rejouer les anciennes commandes. La purge RAM du Pi est déclenchée par requête, non périodique.

Exécuter les suites Gateway et native (170 et 71 tests en v0.9.0 ; 169 et 71 au jalon de l'audit de sécurité). Vérifier métadonnées publiques 200, routes administratives/internes 404, POST /mcp anonyme et bearer invalide 401 avec WWW-Authenticate. Vérifier l'absence de Server et Alt-Svc sur les réponses publiques testées. Utiliser le nom public réel et un réseau mobile distinct pour les contrôles externes. Confirmer manuellement la restitution uniquement avec Enki éveillé et idle ; un rejet pendant le sommeil est attendu. Voir l'architecture pour les risques résiduels.

## Recette finale v0.9.0

6 décembre 2026 : revue ciblée de résilience et d'exploitation, contrôle de santé HTTP 200, correction du contrôle des dépendances et test de non-régression associé. 170 tests Gateway/MCP et 71 tests Native Adapter réussis (241 au total). Les recettes physiques précédentes restent applicables. Tous les scénarios de panne n'ont pas été reproduits sur le matériel.

## Qualification de la distribution générique

Recette de bascule du 6 décembre 2026 : le dépôt indépendant a démarré avec `bash start.sh --public` sur l'infrastructure de référence (six services actifs, DNS Updater absent). `/v1/health` a retourné `status: ok` pour les quatre composants gateway, enki, speech et music. Les 134 versions Kokoro restent conformes après démarrage. La connexion MCP distante existante a retourné idle, disponible et commandes activées, sans commande physique. La recette physique MCP distante a ensuite réussi : parole seule, musique instrumentale originale, puis parole suivie d'un final musical original synchronisé. Les trois commandes ont retourné completed avec vérification explicite d'intégrité audio ; l'utilisateur a confirmé la restitution complète, le placement de la musique, les changements de LED, les mouvements des oreilles et le retour à l'état initial. Une première requête musicale invalide a été refusée avec HTTP 422 avant le succès de la composition corrigée. Aucun rejeu automatique d'un résultat physique incertain. Après la recette physique, le répertoire `/dev/shm/enki-audio` était vide, mode 0700, propriétaire et groupe enki-adapter. Depuis le Mac sur le réseau domestique, 19/19 contrôles HTTPS avec vérification TLS activée ont réussi : 14 chemins interdits en 404 (racine, administration, realm master, documentation, endpoints REST et métriques), trois métadonnées publiques en 200 (ressource MCP, découverte OIDC et JWKS), deux requêtes MCP tools/list en 401 (sans jeton et avec jeton invalide). L'utilisateur a ensuite confirmé quatre contrôles séparés sur réseau mobile, Wi-Fi désactivé : métadonnées publiques de ressource MCP et découverte OIDC accessibles, /admin/ et /docs retournant Not found. Ce contrôle ciblé via navigateur ne constitue pas un audit exhaustif d'exposition externe.

Les trois Caddyfiles ont été adaptés avec succès le 6 décembre 2026 avec des paramètres fictifs. Deux avertissements de formatage, sans erreur de syntaxe. Pour contrôler également la structure JSON de la configuration HTTPS publique, depuis la racine :

```bash
python3 scripts/check_caddy_config.py
```

Ce contrôle a réussi le 6 décembre 2026 avec Caddy sur le Mac de référence : hôte et écoute attendus, HTTP/1.1 et HTTP/2, deux routes MCP, sept motifs de routes d'identité, destinations loopback, en-têtes transmis, administration désactivée, suppression de Server et réponse 404 par défaut. Ce contrôle statique ne lance pas Caddy et ne teste ni les requêtes réelles, ni l'authentification, ni TLS. Il est distinct des 254 tests automatisés et nécessite Caddy installé.


Les trois suites ont été exécutées séparément le 6 décembre 2026 sur macOS : 254 tests réussis. Utiliser désormais `bash test.sh` pour les reproduire sans matériel. Le script autonome a ensuite exécuté les 254 tests avec succès sur macOS ; le premier workflow GitHub Actions sous Ubuntu (commit ee1b65a) a également réussi. Le contrôle statique Caddy, le démarrage HTTPS public sans DNS Updater, l'accès MCP distant existant et la recette physique sur l'infrastructure de référence ont également réussi. Les démarrages autonomes local/OAuth seul, un audit exhaustif d'exposition externe et les opérations DNS facultatives réelles restent des vérifications distinctes ; aucune écriture DNS n'est nécessaire à la qualification. Aucun changement DNS réel n'est requis pour les tests automatisés.
