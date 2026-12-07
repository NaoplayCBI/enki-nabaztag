# Historique des versions

[English](CHANGELOG.md) | [Français](CHANGELOG_FR.md)

## v1.0.1 — Maintenance

- Suppression de l’échafaudage du paquet Python généré et du point d’entrée en ligne de commande provisoire. Le superviseur documenté reste le moyen de lancer les services.
- Description de la distribution Gateway et clarification de la récupération des clés de signature auprès de l’instance Keycloak locale de confiance, indépendamment de l’émetteur OAuth public.
- Correction des imports inutilisés et des problèmes d’analyse statique liés aux variables de boucle et aux fermetures. L’appel à `zip` sur les intervalles adjacents indique explicitement que les séquences ont des longueurs différentes.
- Ajout des contrôles Ruff avec version fixée en CI (règles F et B), avec Python 3.12 comme cible pour la Gateway et les scripts, et Python 3.7 pour l’adaptateur natif autonome.
- Ajout de huit tests comparant les encodeurs MTL indépendants octet par octet. Ils couvrent les sorties valides pour les LED, les oreilles et les animations, leurs durées et les cas de rejet communs. La suite automatisée compte 262 tests.

Les contrats REST et MCP, les versions des dépendances d’exécution, l’adaptateur natif et la configuration de déploiement restent identiques. La recette physique ci-dessous concerne l’implémentation v1.0.0. La mise à jour de maintenance est validée séparément par les suites automatisées.

## v1.0.0 — Première version publique

Première publication des sources, avec des paramètres de déploiement configurables, fondée sur l’implémentation qualifiée le 6 décembre 2026 sur l’infrastructure de référence. Cette publication met à jour les identifiants de version et conserve le comportement à l’exécution. Les résultats des essais matériels et d’intégration ci-dessous précèdent cette mise à jour.

### Capacités

- Synthèse vocale locale en français, musique MIDI originale, commande des LED et des oreilles, animation silencieuse, synchronisation de la parole, de la musique et de la chorégraphie, et consultation de l’état en lecture seule.
- API REST locale authentifiée de la Gateway et sept outils MCP. Accès MCP distant facultatif, protégé par OAuth.
- Adaptateur natif via SSH restreint, transfert audio vérifié par SHA-256, expressions natives synchronisées, stockage audio temporaire privé et résultats de lecture explicites.
- Gestion autonome de la veille par PyNab. Le système ne permet ni l’écoute du foyer ni le réveil distant et ne déclenche ni repli silencieux vers le transport historique ni nouvelle tentative automatique lorsque le résultat est inconnu.

### Distribution des sources

- Licence Apache-2.0 et mentions des composants tiers.
- Nom d’hôte public et paramètres OAuth configurables, mise à jour DNS Gandi facultative, démarrage par défaut en mode local.
- Documentation d’architecture et d’exploitation en anglais et en français, provenance des composants externes et inventaire des paquets de référence.
- Exécution isolée des tests et workflow GitHub Actions avec des permissions en lecture seule.

### Résultats de la recette

- 254 tests automatisés réussis sur macOS et Ubuntu (170 Gateway/MCP, 71 Native Adapter et 13 configuration/DNS).
- Bascule en mode public sur l’infrastructure de référence avec six services, sans DNS Updater, avec des dépendances en bon état, un accès MCP distant et un achèvement natif vérifié pour la parole, la musique originale et l’expression synchronisée. L’utilisateur a confirmé la restitution physique.
- Répertoire temporaire en RAM vide après lecture, avec le propriétaire attendu et les permissions 0700. Les 19 contrôles HTTPS depuis le Mac sur le réseau domestique ont réussi avec vérification du certificat TLS. Quatorze chemins interdits ont renvoyé 404, trois routes publiques de métadonnées ont renvoyé 200 et deux requêtes MCP sans autorisation ont renvoyé 401. L’utilisateur a confirmé quatre contrôles supplémentaires depuis un navigateur sur un réseau mobile externe. Les métadonnées de la ressource MCP et la découverte OIDC étaient accessibles, tandis que `/admin/` et `/docs` étaient bloqués. Ces contrôles ne couvrent pas toute l’exposition au réseau externe.
- Sources et environnement Python de Kokoro reconstruits sur le Mac Apple Silicon de référence, avec 134 versions de distributions conformes. L’intégrité du modèle et de la voix épinglés a été vérifiée et la synthèse réelle d’un MP3 en français a réussi.

Revue de confidentialité avant publication (instantané `a3981ee`, 6 décembre 2026). Gitleaks a analysé 19 commits sans détecter de fuite. Une recherche locale distincte a comparé 19 valeurs privées connues à l’ensemble des 19 commits accessibles et des 134 objets de contenu distincts, sans correspondance. L’historique a une seule racine et aucun commit de fusion. Les 19 champs d’adresse d’auteur et les 19 champs d’adresse de committer utilisent des adresses GitHub noreply. Ces vérifications ciblées ne garantissent pas l’absence de tout secret ou de toute donnée personnelle.

Voir [EXTERNAL_COMPONENTS_FR.md](EXTERNAL_COMPONENTS_FR.md) et le [guide d’exploitation](STARTUP_FR.md) pour le détail des résultats et leurs limites. La recette du déploiement de référence ne qualifie pas une machine vierge et ne couvre pas toute l’exposition HTTPS externe. L’ancien système d’exploitation du Pi, le trafic audio non chiffré sur le réseau local et les interfaces web historiques sans authentification restent des risques documentés. Aucune confirmation acoustique n’est garantie.
