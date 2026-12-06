# Contributing / Contribuer

Enki is an independent personal project for Nabaztag devices running PyNab. Contributions are welcome, including documentation corrections, reproducible bug reports, tests and focused improvements. There is no commitment to accept every change or provide individual installation support.

## Before submitting

Read [README.md](README.md), [ARCHITECTURE.md](ARCHITECTURE.md), [STARTUP.md](STARTUP.md) and [SECURITY.md](SECURITY.md). For substantial architectural or behavioral changes, open a non-sensitive discussion or issue first. Report security issues privately as described in SECURITY.md.

Use an independent checkout and synthetic test data. Never copy a real installation's .env, .api-key, authorized keys, tokens, certificates, logs containing private information, model weights, voice files or SoundFonts into the repository or a pull request.

## Development and tests

The hardware-independent test suites use uv and Python 3.12. The reference Python patch version is 3.12.16.

```bash
cd gateway
uv sync --locked --managed-python --python 3.12.16
cd ..
bash test.sh
```

All three suites must pass; they run from an isolated temporary copy, with no production credentials or physical device required. GitHub Actions also runs them on Ubuntu. The actual deployment supervisor is macOS-specific; passing Linux unit tests does not establish Linux deployment support.

Keep tests deterministic and hardware-independent wherever possible. Add a regression test when changing behavior. If a hardware or integration check is needed, describe precisely what was tested and what remains untested. Do not send physical commands to another person's device without permission.

### Lint

CI also runs Ruff 0.11.13 with the F (Pyflakes) and B (flake8-bugbear) rules. Run the same checks from the repository root without adding a runtime dependency:

```bash
uvx --from ruff==0.11.13 ruff check --target-version py312 gateway scripts
uvx --from ruff==0.11.13 ruff check --target-version py37 native
```

The standalone native adapter must remain compatible with Python 3.7 and the standard library only. Its Ruff target is not a substitute for testing on the actual interpreter. The two independent MTL encoders are compared directly by the hardware-independent tests; keep their behavior aligned.

## Changes and review

Enki uses semantic versioning for its public REST and MCP contracts: patch releases fix defects without breaking compatibility, minor releases add backward-compatible capabilities, and major releases may introduce breaking changes. Review and document any contract change before merging it.

- Keep pull requests focused and explain the problem, design trade-offs, safety impact and evidence.
- Preserve the Gateway's domain-level interfaces and explicit trust boundaries. Native failures must not silently select the legacy transport; unknown outcomes must not trigger automatic replays.
- Keep English and French documentation consistent when changing configuration or behavior. Document changes to local requirements, licenses and trust boundaries; review lockfile diffs.
- Only submit code, assets or documentation you are entitled to contribute. Attribute third-party material and preserve applicable notices. Contributions intentionally submitted for inclusion are governed by section 5 of the [Apache-2.0 license](LICENSE), unless explicitly stated otherwise.

## Français

Les corrections, rapports de bugs reproductibles et améliorations ciblées sont les bienvenus. Pour une évolution importante, discuter d'abord de son périmètre. Aucun engagement de support individuel ou d'acceptation systématique des contributions.

Lire [README_FR.md](README_FR.md), [ARCHITECTURE_FR.md](ARCHITECTURE_FR.md), [STARTUP_FR.md](STARTUP_FR.md) et [SECURITY.md](SECURITY.md). Utiliser un clone indépendant et des données fictives. Les commandes ci-dessus préparent les dépendances verrouillées puis lancent les trois suites sans matériel. Exécuter également les deux commandes Ruff depuis la racine ; elles distinguent Python 3.12 côté Mac et Python 3.7 côté adaptateur. Préserver la compatibilité des deux encodeurs MTL et leurs tests de parité. Ajouter des tests de non-régression et préciser les éventuelles recettes physiques réalisées. Ne pas affaiblir les contrôles d'autorisation, introduire de repli implicite ou de rejeu automatique.

Enki applique le versionnement sémantique à ses contrats publics REST et MCP : les versions correctives corrigent les défauts sans rupture, les versions mineures ajoutent des capacités rétrocompatibles et les versions majeures peuvent introduire des ruptures de compatibilité. Toute modification d'un contrat doit être examinée et documentée avant intégration.

Mettre à jour les deux versions de la documentation et conserver les mentions de licence. Ne soumettre que des contenus dont on détient les droits nécessaires. Les contributions intentionnellement proposées à l'intégration relèvent de la section 5 de la licence Apache-2.0, sauf indication explicite contraire.
