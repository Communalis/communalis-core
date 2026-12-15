# Contribution

## Travail sur une fonctionnalité

1. Créer une branche dont le préfixe correspond au type de changement, par exemple `feat/<nom>`, `fix/<nom>` ou `docs/<nom>`.
2. Respecter les contrats Pydantic et les interfaces existantes.
3. Ajouter les tests unitaires ou d'intégration concernés.
4. Ouvrir une Pull Request vers `develop`.
5. Attendre la revue du responsable technique.

Chaque PR doit représenter une seule fonctionnalité, correction ou évolution cohérente. Les agents IA ne doivent pas transformer une demande en refonte globale en une seule PR.

## Branche initiale

- `main` : version stable.
- `develop` : intégration.
- `feat/<nom>` : une fonctionnalité atomique.
- `fix/<nom>` : une correction atomique.
- `docs/<nom>` : documentation.

Le préfixe de branche reprend le type Conventional Commit (`feat`, et non `feature`). Par exemple, la branche `feat/retriever-bm25` peut contenir des commits `feat(retrieval): ajouter le retriever BM25`. Les branches `fix/*` et `docs/*` suivent le même principe.

Pousser directement sur `main` est interdit dès que le dépôt distant est configuré.

## Messages de commit

Format imposé:

```text
type(scope): description en francais
```

Types autorisés:

- `feat`: fonctionnalité;
- `fix`: correction;
- `docs`: documentation;
- `style`: formatage;
- `refactor`: refactorisation sans changement fonctionnel;
- `perf`: performance;
- `test`: tests;
- `build`: système de build ou dépendances;
- `ci`: automatisation;
- `chore`: maintenance;
- `revert`: annulation.

Exemples:

```text
feat(retrieval): ajouter le retriever BM25
fix(api): corriger la validation du champ scope
docs(securite): documenter les règles du corpus
test(api): couvrir le refus sans source
```

Configurer le hook local:

```powershell
git config core.hooksPath .githooks
```

Une Pull Request doit utiliser le même format pour son titre.

## Changements structurants

Tout changement d'interface interne ou d'API doit être accompagné d'une mise à jour de:

- la documentation;
- les contrats Pydantic;
- les tests dépendants;
- les décisions d'architecture, si nécessaire.
