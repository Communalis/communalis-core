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
