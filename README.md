# Communalis

Socle minimal de la V1: backend FastAPI modulaire, interface web independante et contrats remplaçables pour le retrieval, la generation et les futurs connecteurs de données.

## Demarrage backend

```powershell
uv sync --group dev
uv run uvicorn backend.app.main:app --reload
```

`uv` gere Python, les dependances, le fichier `uv.lock` et les environnements virtuels. Il offre une resolution deterministe et plus rapide que `pip` seul. Le gestionnaire de package reste `npm` pour le frontend, avec `package-lock.json` versionne.

## Persistance

La base locale par défaut est SQLite (`data/communalis.db`). La variable
`COMMUNALIS_DATABASE_URL` permet de choisir une autre base, par exemple
`postgresql+psycopg://utilisateur:mot_de_passe@localhost:5432/communalis`.
Appliquer le schéma avec `uv run alembic upgrade head`. Ne pas versionner les
identifiants de connexion.

Documentation locale:

- API: `http://127.0.0.1:8000/docs`
- Santé: `http://127.0.0.1:8000/v1/health`

## Ingestion documentaire

Les extensions acceptées sont `.md`, `.txt` et `.pdf`. Les fichiers Markdown et texte doivent être en UTF-8. Les PDF doivent contenir
une couche de texte extractible; les PDF numérisés sans texte et l'OCR ne sont
pas pris en charge. Une extension inconnue ou un fichier illisible provoque
une erreur d'ingestion explicite.

Après avoir ajouté les entrées autorisées au manifeste, depuis la racine du
dépôt:

```powershell
uv run python scripts/ingest.py --root "C:\chemin\vers\documents"
uv run python scripts/rebuild_index.py
```

Le champ `path` du manifeste est relatif à la racine passée avec `--root`.
L'ingestion écrit les passages dans `data/processed/passages.jsonl`, puis la
reconstruction écrit l'index BM25 dans `data/index/index.json`. Garder les
documents sources hors Git s'ils sont sensibles ou non publiables.

## Demarrage frontend

```powershell
cd frontend
npm install
npm run dev
```

## Structure

- `backend/app/api`: routes HTTP
- `backend/app/orchestration`: coordination des composants
- `backend/app/ingestion`: préparation des documents
- `backend/app/retrieval`: moteurs de recherche interchangeables
- `backend/app/generation`: fournisseurs de modèles interchangeables
- `backend/app/governance`: sources, permissions et refus
- `backend/app/connectors`: interfaces reservées aux données applicatives de la V2
- `backend/app/schemas`: contrats Pydantic partagés
- `data`: corpus, manifeste, index et évaluations
- `scripts`: validation, ingestion et reconstruction

Les originaux sensibles ne doivent pas être ajoutés au dépôt Git.
