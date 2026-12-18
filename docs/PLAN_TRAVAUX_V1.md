# Registre des travaux — Communalis V1

## Objectif et mode d'emploi

Ce registre découpe la V1 en livrables attribuables. Il distingue le travail
technique testable sur des données synthétiques de la validation métier qui
nécessite le corpus autorisé.

Une ligne correspond à une brique cohérente et à un responsable unique. Avant
de commencer, le développeur réserve la tâche avec le coordinateur. Pour éviter
les conflits sur ce fichier partagé, le coordinateur centralise les changements
de responsable, de statut et de notes dans une mise à jour séquentielle. Les
détails d'implémentation et les résultats de tests restent dans la PR de la
tâche.

Statuts autorisés : `À faire`, `En cours`, `Bloqué`, `En revue`, `Terminé`.
Remplacer `À attribuer` par le nom du responsable quand la tâche est réservée.
Ne pas démarrer une tâche bloquée avant que sa dépendance soit satisfaite.

Pour chaque tâche technique : branche `feat/<nom>` pour une fonctionnalité,
`fix/<nom>` pour une correction ou `docs/<nom>` pour la documentation; les tests
associés font partie de la PR. Respecter les commits en français et ouvrir la PR
vers `develop`.
Les chemins indiqués sont réservés au responsable de cette tâche pendant son
travail; demander une coordination avant de toucher un chemin déjà attribué.

## Décisions et limites de validation

- Le corpus du pilote porte sur SysWoe, SCoPE, Kiosk Kollectif et PLUS.
- Les données de test écrites avant la collecte doivent être entièrement
  synthétiques. Ne pas inventer des exemples présentés comme des faits réels
  sur ces solutions.
- La collecte et la validation humaine des droits sont en cours. Les documents
  bruts, confidentiels ou non autorisés ne doivent pas être ajoutés à Git ni
  envoyés dans une image Docker.
- Les choix discutés pour les conversations sont SQLAlchemy 2.x et Alembic,
  configuration compatible avec SQLite et PostgreSQL, identifiant opaque côté
  navigateur et transcript côté serveur. La fenêtre de contexte proposée est
  de dix messages précédents. Sans authentification, ne pas utiliser de données
  personnelles ou confidentielles. Une politique de suppression automatique
  n'est pas prévue à ce stade.
- Les tests synthétiques démontrent le fonctionnement technique, pas la qualité
  des réponses sur le corpus réel. Les performances métier ne seront évaluées
  qu'après validation du corpus et des questions de référence.

## Tableau de suivi

| ID | Travail et résultat attendu | Dépend de | Fichiers réservés | Responsable | Statut | Notes / vérification |
|---|---|---|---|---|---|---|
| C0 | Collecter les documents des quatre solutions et confirmer provenance, version, propriétaire, autorisation, restrictions et formats; préparer des questions de référence. | — | Aucun fichier de code; documents dans l'espace approuvé convenu | Théophile (équipe de collecte) | En cours | Ne transmettre au dépôt que les documents approuvés et admissibles au stockage choisi. |
| T1 | Stabiliser le contrat d'un passage indexable et d'une source citée : identifiants, titre, solution, texte, page et score lorsque pertinent. Ajouter des tests de validation du contrat avec données synthétiques. | — | `backend/app/schemas/contracts.py`, `backend/tests/test_contracts.py` | jerryjunior1 | Terminé | Contrat et tests synthétiques fusionnés dans `develop` (#7). |
| T2 | Découper du texte normalisé en passages traçables; définir les règles de taille et de chevauchement, tester les cas vides, courts et longs, la conservation des métadonnées et le rejet des paramètres non entiers. Ne pas choisir d'extracteur PDF/Office sans connaître les formats du corpus. | T1 | `backend/app/ingestion/chunking.py`, `backend/tests/test_chunking.py` | jerryjunior1 | Terminé | Découpage, métadonnées et validation entière des paramètres (`chunk_size`, `chunk_overlap`, `start_index`) fusionnés dans `develop` (#8, #13). Les lecteurs de formats restent hors périmètre (R1). |
| T3 | Construire un stockage d'index local reproductible, avec chargement, validation et erreurs explicites; ajouter une commande de reconstruction. | T1, T2 | `backend/app/retrieval/index_store.py`, `scripts/rebuild_index.py`, `backend/tests/test_index_store.py` | jerryjunior1 | Terminé | Stockage et reconstruction fusionnés dans `develop` (#15). Tests synthétiques et chaîne CLI ingestion → index vérifiés. |
| T4 | Implémenter BM25 : classement, limite `k`, filtres de périmètre et de solution, résultats vides. | T1, T3 | `backend/app/retrieval/bm25.py`, `backend/tests/test_bm25.py` | jerryjunior1 (Jerry) | Terminé | BM25 et filtres fusionnés dans `develop` (#19); tests synthétiques passés. |
| T5 | Transformer un manifeste et des textes d'entrée autorisés en passages normalisés avec validation et erreurs explicites. | T1, T2 | `scripts/ingest.py`, `backend/tests/test_ingest_script.py` | zcodeur 228 | Terminé | Ingestion de textes UTF-8 normalisés et écriture JSONL fusionnées dans `develop` (#17); tests synthétiques passés. Les lecteurs de formats réels et les pages restent dans R1. |
| T6 | Brancher le retriever dans l'API; couvrir une réponse sourcée et le refus lorsque la recherche ne fournit pas de preuve suffisante. | T1, T4 | `backend/app/api/dependencies.py`, `backend/tests/test_ask.py` | jerryjunior1 (Jerry) | Terminé | BM25 branché à l'API; réponses sourcées et refus couverts par des tests synthétiques, fusionnés dans `develop` (#21). |
| T7 | Créer une évaluation technique reproductible sur des questions et documents synthétiques : pertinence des résultats, respect des filtres et cas sans réponse. | T4, T6 | `backend/app/evaluation/`, `backend/tests/test_evaluation.py` | jerryjunior1 (Jerry) | Terminé | Évaluation synthétique reproductible de la pertinence, des filtres, des refus et des citations; PR #26 fusionnée. Les tests dédiés passent; cela ne valide pas la qualité métier sur le corpus réel (R2). |
| T8 | Présenter les réponses, citations (titre et page si disponible), chargement, refus et erreurs API dans l'interface. | T1, T6 | `frontend/src/main.jsx`, `frontend/src/styles.css` | zcodeur 228 | Terminé | Interface responsive avec réponses, citations, chargement, refus et erreurs API; build Vite vérifié; PR #23 fusionnée. |
| D1 | Ajouter la persistance des conversations et messages avec SQLAlchemy 2.x, migrations Alembic et configuration sélectionnant SQLite ou PostgreSQL. | — | `pyproject.toml`, `uv.lock`, `alembic.ini`, `backend/app/persistence/`, `backend/app/core/database.py`, `backend/migrations/`, `backend/tests/test_persistence.py` | @leadertgn | Terminé | Un seul responsable pour les dépendances et la configuration DB. Pas de SQL brut dans les repositories; tester les migrations et le stockage. |
| D2 | Ajouter la création, la reprise et la suppression manuelle d'une conversation; persister le transcript et ne transmettre au générateur que la fenêtre de contexte convenue. | D1, T6 | `backend/app/api/routes/conversations.py`, `backend/app/conversations/`, `backend/app/api/routes/ask.py`, `backend/app/orchestration/pipeline.py`, `backend/app/schemas/contracts.py`, `backend/tests/test_conversations.py`, `backend/tests/test_ask_history.py` | zcodeur 228 | Terminé | Réalisée par zcodeur 228 (initialement attribuée à Mathias); création, reprise, suppression, transcript persistant et fenêtre de dix messages précédents; suite backend (95 tests) passée avec `uv run pytest`; PR #24 fusionnée. L'identifiant seul n'est pas une authentification. |
| D3 | Conserver l'identifiant de conversation côté navigateur et permettre de reprendre le parcours selon les contrats API; afficher les états d'erreur associés. | D2, T8 | `frontend/src/main.jsx`, `frontend/src/styles.css` | zcodeur 228 | Terminé | Identifiant conservé dans localStorage, transcript restauré via l'API, création si l'identifiant est absent ou invalide et état de reprise avec nouvel essai; build Vite vérifié. PR #27 fusionnée. |
| R1 | Implémenter les lecteurs des formats réellement reçus et approuvés; conserver page et métadonnées jusqu'au chunk. | C0, T2, T5 | `backend/app/ingestion/readers/`, `backend/tests/test_document_readers.py` | @leadertgn | En cours | Formats confirmés: `.md`, `.txt`, `.pdf` avec texte extractible; documents sans images ni tableaux, sans OCR. Lecteurs modulaires et flux PDF jusqu'à la réponse API vérifiés sur fixtures synthétiques; 103 tests backend passés. Valider sur des échantillons réels autorisés dans R2. |
| R2 | Exécuter le pipeline sur le corpus approuvé, vérifier ingestion, index, sources, filtres, refus et qualité des réponses sur les questions de référence. | C0, R1, T4, T7 | `data/manifest.jsonl`; données sources dans l'emplacement approuvé, hors Git si elles ne sont pas publiables | À attribuer — responsable corpus | Bloqué | Les jeux réels et comptes rendus ne sont versionnés que s'ils sont autorisés et ne divulguent aucune information sensible. Consigner les limites et résultats agrégés. |
| R3 | Valider le parcours complet du pilote et documenter les commandes reproductibles, limites connues et critères de passage à une démo. | T7, T8, D2, D3, R2 | `README.md`, `docs/COMMUNALIS_V1_CADRAGE.md` | À attribuer — responsable intégration | Bloqué | Déclarer la V1 prête à évaluer seulement après validation réelle; ne pas confondre succès des tests synthétiques et qualité métier. |

## Points de vigilance différés

Ces constats sont consignés pour être traités au bon moment; ils ne justifient
pas une refonte préventive pendant les travaux en cours.

- **Avant l'ingestion du corpus réel (C0/R2) :** confirmer les règles
  d'autorisation, de licence et de sensibilité. Harmoniser ensuite ces règles
  entre `scripts/validate.py` et `scripts/ingest.py`. Le validateur accepte
  actuellement un manifeste vide comme valide; ce résultat ne signifie pas
  qu'un corpus a été vérifié.
- **Après confirmation des formats (R1) :** les lecteurs `.md`, `.txt` et PDF
  textuels sont séparés par extension; les PDF sans texte extractible et les
  formats inconnus sont rejetés. Vérifier la pagination et les métadonnées sur
  des exemples autorisés dès qu'ils sont disponibles. L'OCR reste hors périmètre.
- **Validation du retrieval (T4/T6/T7) :** BM25 et l'évaluation technique
  synthétique T7 sont terminés. Valider le retrieval et la qualité sur un petit
  échantillon réel autorisé dans R2.
- **Stockage de `content` :** conserver pour le pilote le texte d'un passage
  dans le JSONL et l'index dérivé. Ne revoir cette duplication que si les
  mesures du corpus pilote montrent un problème de volume ou de performance.

## Règles de clôture

Une tâche passe à `En revue` quand sa PR est ouverte vers `develop`, et à
`Terminé` après fusion et vérification des contrôles requis. En cas de blocage,
indiquer dans les notes la dépendance manquante et la personne à solliciter.

La revue vérifie le périmètre, les fichiers attribués, les tests, la
documentation liée, les données introduites et les résultats CI. Une tâche
n'est pas terminée simplement parce que son code fonctionne sur des fixtures
synthétiques si son critère exige une validation sur le corpus réel.
