# Regles de securite du depot

## Avant le premier commit

- Aucun fichier `.env`, secret, cle privee ou certificat n'est autorise.
- `.env.example` ne contient que des noms de variables sans valeur sensible.
- `data/raw`, `data/interim`, `data/processed` et `data/index` sont ignores.
- Les documents internes, donnees personnelles et corpus non autorises ne sont pas versionnes.
- Les fichiers produits par les outils sont ignores, notamment `node_modules`, `.venv` et les dossiers de build.
- Les secrets decouverts dans l'historique doivent etre revoques avant toute publication.

## Protections exigees

- Activer l'analyse Gitleaks sur les Pull Requests.
- Activer la branche protegee sur `main` et `develop`.
- Interdire les push directs.
- Exiger une revue approuvee avant fusion.
- Exiger les controles CI.
- Exiger une conversation resolue avant fusion.
- Ne jamais integrer une synthese IA comme source originale validee.
