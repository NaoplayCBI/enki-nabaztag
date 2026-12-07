# Contribuer

[English](CONTRIBUTING.md) | [Français](CONTRIBUTING_FR.md)

Enki est un projet personnel indépendant pour les Nabaztag équipés de PyNab. Les corrections de documentation, les signalements de bogues reproductibles, les tests et les améliorations ciblées sont les bienvenus. Le projet ne s’engage ni à accepter chaque proposition ni à fournir une assistance individuelle à l’installation.

## Avant de soumettre une contribution

Lire [README_FR.md](README_FR.md), [ARCHITECTURE_FR.md](ARCHITECTURE_FR.md), [STARTUP_FR.md](STARTUP_FR.md) et [SECURITY_FR.md](SECURITY_FR.md). Pour toute évolution importante de l’architecture ou du comportement, ouvrir d’abord une discussion ou une issue sans informations sensibles. Signaler les vulnérabilités en privé en suivant la [politique de sécurité](SECURITY_FR.md).

Utiliser un clone indépendant et des données de test fictives. Ne jamais copier dans le dépôt ou une pull request les fichiers `.env` ou `.api-key`, les clés autorisées, les jetons, les certificats, les journaux contenant des informations privées, les poids de modèles, les fichiers de voix ou les SoundFonts d’une installation réelle.

## Développement et tests

Les suites de tests indépendantes du matériel utilisent uv et Python 3.12. La version corrective Python de référence est la 3.12.16.

```bash
cd gateway
uv sync --locked --managed-python --python 3.12.16
cd ..
bash test.sh
```

Les trois suites doivent réussir. Elles s’exécutent dans une copie temporaire isolée, sans identifiants de production ni appareil physique. GitHub Actions les exécute aussi sur Ubuntu. Le superviseur de déploiement est propre à macOS. La réussite des tests unitaires sous Linux ne valide pas un déploiement sous Linux.

Garder autant que possible les tests déterministes et indépendants du matériel. Ajouter un test de non-régression lors d’un changement de comportement. Si un contrôle matériel ou d’intégration est nécessaire, préciser ce qui a été testé et ce qui reste à vérifier. Obtenir l’autorisation du propriétaire avant d’envoyer des commandes physiques à son appareil.

### Analyse statique

L’intégration continue exécute également Ruff 0.11.13 avec les règles F (Pyflakes) et B (flake8-bugbear). Exécuter les mêmes contrôles depuis la racine du dépôt, sans ajouter de dépendance d’exécution.

```bash
uvx --from ruff==0.11.13 ruff check --target-version py312 gateway scripts
uvx --from ruff==0.11.13 ruff check --target-version py37 native
```

L’adaptateur natif autonome doit rester compatible avec Python 3.7 et sa seule bibliothèque standard. La cible Ruff ne remplace pas un test avec l’interpréteur réel. Les tests sans matériel comparent directement les deux encodeurs MTL indépendants. Garder leur comportement cohérent.

## Documentation

L’anglais est la langue de référence du dépôt. Placer chaque document destiné aux lecteurs dans deux fichiers du même répertoire : `NOM.md` en anglais et `NOM_FR.md` en français. Ajouter les liens vers les deux versions juste sous le titre, orienter les liens internes vers la langue de lecture et référencer tout nouveau document dans les deux index à la racine du dépôt.

Mettre à jour les deux versions dans la même pull request. Garder les exemples de code, les commandes, les diagrammes techniques et les données de qualification cohérents entre les langues. Préserver les fichiers légaux [LICENSE](LICENSE) et [NOTICE](NOTICE), et conserver un seul modèle de pull request GitHub en anglais.

## Modifications et revue

Enki applique le versionnement sémantique à ses contrats publics REST et MCP. Les versions correctives corrigent les défauts sans rupture, les versions mineures ajoutent des capacités rétrocompatibles et les versions majeures peuvent introduire des ruptures de compatibilité. Examiner et documenter toute modification de contrat avant intégration.

- Garder chaque pull request ciblée et expliquer le problème, les compromis de conception, les conséquences pour la sécurité et les éléments de vérification.
- Préserver les interfaces métier de la Gateway et ses frontières de confiance explicites. Un échec du transport natif ne doit jamais déclencher un repli implicite vers le transport historique. Un résultat inconnu ne doit jamais être rejoué automatiquement.
- Documenter les changements qui touchent aux prérequis locaux, aux licences ou aux frontières de confiance. Examiner le diff du lockfile.
- Soumettre uniquement les contenus, le code et les ressources que l’on est en droit de contribuer. Attribuer les contenus tiers et préserver les mentions applicables. Les contributions intentionnellement proposées à l’intégration relèvent de la section 5 de la [licence Apache-2.0](LICENSE), sauf indication explicite contraire.
