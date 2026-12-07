# Politique de sécurité

[English](SECURITY.md) | [Français](SECURITY_FR.md)

Enki commande un appareil physique dans un foyer. La sécurité et la confidentialité priment sur la facilité d’utilisation. Ce projet personnel est distribué sous licence Apache-2.0, sans engagement d’assistance ni de délai de réponse.

## Périmètre pris en charge

Signaler les problèmes qui touchent la version de référence actuelle (v1.0.1) ou la branche `main` actuelle. Aucune durée de maintenance n’est garantie pour les versions antérieures. Les projets tiers et les systèmes d’exploitation suivent leurs propres politiques de maintenance.

## Signalement privé des vulnérabilités

Utiliser le [formulaire de signalement privé du dépôt](https://github.com/NaoplayCBI/enki-nabaztag/security/advisories) lorsqu’il est disponible. Sinon, demander au mainteneur d’établir un canal confidentiel sans divulguer publiquement les détails de la vulnérabilité. Ne publier aucun exploit, identifiant, détail de vulnérabilité ni donnée personnelle de déploiement dans une issue, une discussion ou une pull request publique.

Indiquer la version ou le commit concerné, le composant, les prérequis, l’impact et les étapes de reproduction en environnement isolé. Masquer les secrets et les informations du foyer. Utiliser des noms d’hôtes, des adresses, des identifiants et des données de test fictifs. Coordonner la divulgation avec le mainteneur. Obtenir l’autorisation explicite du propriétaire avant de tester une installation domestique réelle.

## Limites de déploiement

- Ne jamais exposer directement à Internet le Pi, Nabd, NabWeb, NabBlockly, l’API REST locale de la Gateway, le service de synthèse vocale, PostgreSQL ou les interfaces d’administration.
- Le mode public facultatif expose uniquement les routes MCP et du fournisseur d’identité prévues via Caddy, avec OAuth et une autorisation explicite par identité et rôle. Vérifier le pare-feu, TLS, les permissions sur les secrets locaux et la liste des routes autorisées avant de l’activer.
- Utiliser l’adaptateur natif de référence via SSH restreint, avec l’audio vérifié et l’expression activés. Éviter tout repli implicite vers le transport HTTP historique non authentifié.
- L’installation historique du Pi testée utilise un système d’exploitation obsolète. Les restrictions réseau atténuent les risques, qui subsistent. Le trafic audio sur le réseau local circule sans chiffrement et les interfaces web historiques restent dépourvues d’authentification. Enki ne convient ni aux alertes d’urgence ni aux usages critiques pour la sécurité.
- Une commande native terminée ne garantit pas que le message a été entendu. Un résultat inconnu ne doit jamais déclencher de nouvelle tentative automatique. Respecter l’état de veille et la désactivation locale des commandes.
- Enki ne permet ni l’écoute du foyer ni l’accès au microphone. Éviter de transmettre des informations que les destinataires ou les personnes présentes ne devraient pas entendre.

Voir [ARCHITECTURE_FR.md](ARCHITECTURE_FR.md), [STARTUP_FR.md](STARTUP_FR.md) et [EXTERNAL_COMPONENTS_FR.md](EXTERNAL_COMPONENTS_FR.md) pour les contrôles, l’environnement de référence et les limites. Signaler également les vulnérabilités des composants tiers selon la procédure de sécurité du projet amont concerné.
