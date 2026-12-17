# Communalis V1

## Document de cadrage technique

- **Portée:** SysWoe, SCoPE, Kiosk Kollectif et PLUS
- **Statut:** Proposition de travail à valider collectivement
- **Base:** documentation technique Communalis existante
- **Principe directeur:** construire un seul noyau Communalis centralisé, modulaire et remplaçable

Ce document complète la documentation existante. Il ne constitue pas une décision technique déjà figée. Les équipes restent libres de proposer des améliorations, à condition qu'elles préservent les contrats communs, la traçabilité, la gouvernance et la compatibilité avec la V2.

## État de l'implémentation au 17 décembre 2026

T1, T2, T3, T4, T5, T6 et D1 sont intégrées dans `develop`. T7 est attribuée à
Jerry, T8 à zcodeur 228 et D2 à Mathias; ces tâches restent à faire. C0 est en
cours avec Théophile et l'équipe de collecte. Les tests actuels utilisent des
données synthétiques; aucun résultat sur le corpus réel n'est établi. Le
manifeste du dépôt est encore vide.

Le parcours d'ingestion livré accepte des fichiers texte UTF-8 normalisés
déclarés dans le manifeste, vérifie le booléen `consent`, le chemin et
l'empreinte SHA-256, puis écrit un passage par ligne dans
`data/processed/passages.jsonl`. Les lecteurs PDF/Office et la conservation des
pages restent à réaliser dans R1. La reconstruction produit un index local
reproductible à partir de ces passages. BM25 est maintenant branché à
`/v1/ask` (T6); en l'absence d'index exploitable, l'API conserve le
comportement de refus.

Dans le contrat `Passage`, `content` désigne le texte normalisé d'un seul
passage, et non le document complet ni un résumé généré. Le JSONL traité est la
source de référence; l'index local actuel en conserve aussi les passages. Cette
duplication est acceptable pour le corpus pilote et ne doit être optimisée
qu'en fonction de mesures réelles.

## 1. Objectif de la V1

Fournir une interface conversationnelle indépendante permettant de poser des questions sur HubCity et ses solutions à partir d'un corpus documentaire autorisé.

Une démonstration V1 réussie doit permettre à l'utilisateur de:

1. discuter avec Communalis;
2. obtenir une réponse fondée sur les documents;
3. consulter les documents et passages utilisés;
4. poursuivre la conversation;
5. recevoir un refus explicite lorsque les informations sont insuffisantes.

La V1 ne doit pas être présentée comme un agent connecté aux bases opérationnelles.

### Hors périmètre

- actions dans les quatre solutions;
- modification de données;
- synchronisation temps réel;
- SQL libre exécuté par le modèle;
- authentification mutualisée;
- prédictions ou décisions autonomes;
- données personnelles, financières ou privées non autorisées;
- agents capables d'agir sans validation humaine.

## 2. Principes architecturaux

1. **Un noyau unique:** chaque interface utilise Communalis, qui possède les règles, le RAG, les sources et l'orchestration communs.
2. **Monolithe modulaire:** un seul backend FastAPI déployé, organisé en modules indépendants. La modularité ne nécessite pas des microservices.
3. **Contrats explicites:** les composants communiquent uniquement par des interfaces et des schémas partagés.
4. **Remplaçabilité:** BM25 peut devenir une recherche hybride, l'extracteur PDF peut changer et le fournisseur LLM peut être remplacé sans réécrire l'orchestrateur ni l'API.
5. **Contrôles à l'intégration:** les changements passent par Pull Request, tests et revue technique.
6. **Connaissance séparée des opérations:** les documents sont gérés par le RAG; les données structurées et les actions appartiendront à la future couche de connecteurs.

## 3. Architecture V1

```text
Utilisateur
    |
    v
Interface de chat
    |
    v
API Communalis
    |
    v
Orchestrateur
    |--> Ingestion documentaire
    |--> Retrieval documentaire
    |--> Gouvernance
    `--> Génération
```

### Responsabilités

| Module | Responsabilité |
|---|---|
| `api` | validation des requêtes, endpoints, réponses structurées |
| `core` | configuration, sécurité, fonctions communes |
| `schemas` | contrats Pydantic centralisés |
| `ingestion` | extraction, nettoyage, découpage et métadonnées |
| `retrieval` | recherche des passages pertinents |
| `generation` | formulation de réponses à partir du contexte autorisé |
| `governance` | provenance, permissions, citations et refus |
| `orchestration` | coordination du flux de bout en bout |
| `connectors` | emplacements réservés pour les futurs adaptateurs applicatifs |

## 4. Flux d'une question

1. Le frontend envoie un message et, si nécessaire, l'identifiant de conversation.
2. L'API valide la requête.
3. L'orchestrateur récupère le contexte conversationnel utile.
4. Le retriever recherche les passages autorisés.
5. La gouvernance vérifie les sources et la pertinence.
6. En cas d'information insuffisante, le système retourne un refus.
7. Sinon, le générateur produit une réponse fondée sur le contexte.
8. L'API retourne la réponse, les sources et un statut.

Le chunking et les embeddings des documents ne sont exécutés qu'à l'inclusion ou à la mise à jour d'un document. Ils ne sont pas exécutés pour chaque question.

## 5. Contrats initiaux

### Retriever

```python
class Retriever:
    def search(
        self,
        query: str,
        *,
        scope: str,
        solutions: list[str] | None,
        k: int,
    ) -> list["RetrievalResult"]:
        raise NotImplementedError
```

Le résultat doit contenir au minimum:

```json
{
  "chunk_id": "kiosk-security-001-chunk-03",
  "doc_id": "kiosk-security-001",
  "solution": "kiosk",
  "content": "Avant toute utilisation...",
  "page": 4,
  "score": 0.82
}
```

### Generator

```python
class Generator:
    def generate(
        self,
        messages: list[dict],
        context: list["RetrievalResult"],
    ) -> "GeneratedAnswer":
        raise NotImplementedError
```

### API de question

```http
POST /v1/ask
Content-Type: application/json
```

```json
{
  "question": "Quelles sont les conditions de location ?",
  "scope": "ecosystem",
  "language": "fr",
  "conversation_id": null
}
```

Réponse:

```json
{
  "answer": "Avant d'utiliser un outil...",
  "answerable": true,
  "sources": [
    {
      "doc_id": "kiosk-location-001",
      "title": "Guide de location",
      "page": 3
    }
  ],
  "retriever": "bm25",
  "generator": "extractive",
  "trace_id": "..."
}
```

Les champs publics doivent rester compatibles. Toute suppression ou modification d'un champ obligatoire déclenche une nouvelle version de l'API.

### Origine et périmètre

Deux notions doivent rester distinctes:

- `client_application`: interface technique ayant transmis la requête;
- `scope`: périmètre documentaire autorisé.

La valeur initiale recommandée est `scope: ecosystem`. Une solution intégrée peut transmettre son nom comme origine technique sans obligatoirement limiter automatiquement la recherche à cette solution.

En V1, les identifiants utilisateurs des solutions ne doivent pas être considérés comme interchangeables. L'identité mutualisée appartiendra à la V2.

## 6. Recherche documentaire

Le choix initial recommandé est BM25:

- léger;
- fonctionnant sur CPU;
- adapté aux termes précis, noms propres et acronymes;
- remplaçable par recherche dense ou hybride.

Le retriever doit exposer une interface commune pour permettre les évolutions suivantes:

```text
retrieval/
├── base.py
├── bm25.py
├── dense.py
└── hybrid.py
```

La recherche vectorielle n'est pas obligatoire en V1. Elle sera ajoutée après mesure des limitations de BM25 sur le jeu d'évaluation réel.

## 7. Documents et stockage

Les documents ne sont pas récupérés automatiquement dans toutes les solutions. Leur intégration suit un processus contrôlé.

```text
data/
├── raw/
│   ├── hubcity/
│   ├── syswoe/
│   ├── scope/
│   ├── kiosk/
│   └── plus/
├── interim/
├── processed/
├── index/
├── sample/
├── eval/
└── manifest.jsonl
```

| Élément | Rôle |
|---|---|
| `raw/` | originaux reçus, conservés sans modification |
| `interim/` | extraction, OCR et résultats intermédiaires |
| `processed/` | textes normalisés et chunks |
| `index/` | index reconstructible |
| `sample/` | corpus de démonstration |
| `eval/` | questions et sources attendues |
| `manifest.jsonl` | registre de provenance des documents |

Les documents sensibles ou confidentiels ne doivent pas être publiés dans le dépôt Git. Les index, données intermédiaires et résultats traités doivent être reconstruisibles.

### Manifeste documentaire

Chaque document possède une ligne JSON dans `manifest.jsonl`:

```json
{
  "doc_id": "kiosk-security-001",
  "title": "Guide de sécurité des outils",
  "solution": "kiosk",
  "source": "internal_document",
  "license": "authorized_internal",
  "consent": true,
  "sensitivity": "internal",
  "path": "data/raw/kiosk/security.txt",
  "sha256": "..."
}
```

Le manifeste est un registre de provenance, pas une base de données obligatoire. Une base de données pourra ultérieurement gérer les utilisateurs, conversations, journaux ou autorisations dynamiques si un besoin concret apparaît.

Le booléen `consent` ne remplace pas la vérification humaine de la provenance,
de la licence et de la sensibilité. La politique d'admissibilité et son
application cohérente par les validateurs doivent être confirmées avec C0 avant
l'ingestion du corpus réel. L'exemple illustre le type attendu par le code; il
ne vaut pas approbation d'un document réel.

### Cycle d'un document

```text
Réception
  -> vérification humaine de la provenance
  -> stockage de l'original
  -> ajout au manifeste
  -> validation du manifeste et du sha256
  -> extraction et nettoyage
  -> chunking
  -> indexation
  -> relecture et tests
```

Les outils IA peuvent assister le nettoyage, la classification ou la synthèse. Ils ne valident pas eux-mêmes l'exactitude du contenu. Une synthèse IA ne doit jamais remplacer le document source.

## 8. Fiabilité et gouvernance

La gouvernance vérifie les quatre éléments suivants:

1. **Sources:** afficher les références vérifiables des documents utilisés.
2. **Autorisations:** exclure les documents non autorisés avant transmission au modèle.
3. **Refus:** ne pas inventer une réponse quand les résultats sont insuffisants ou hors corpus.
4. **Tests:** mesurer régulièrement retrieval, fidélité, citations et refus.

Une métadonnée de sensibilité doit être appliquée par le code. Elle ne constitue pas une protection suffisante si elle n'est pas utilisée par les filtres de recherche et de génération.

Le système doit refuser notamment:

- les informations absentes du corpus;
- les données personnelles ou sensibles;
- les informations contradictoires;
- les demandes nécessitant une donnée temps réel;
- les opérations non autorisées.

## 9. Conversations

La V1 conserve un historique minimal:

- identifiant de conversation;
- rôle;
- message;
- horodatage.

Les anciennes conversations ne doivent pas être envoyées indéfiniment au modèle. Une politique de résumé ou de fenêtre glissante devra être définie sans perte des sources utilisées.

La durée de conservation, la suppression et les données personnelles doivent être décidées avant tout déploiement.

## 10. Tests et évaluation

### Corpus d'évaluation

`data/eval/questions.jsonl` contient une question, les sources attendues et le comportement attendu.

```json
{
  "question": "Quelles sont les conditions de location ?",
  "expected_doc_ids": ["kiosk-location-001"],
  "expected_behavior": "answer"
}
```

```json
{
  "question": "Quel est le solde individuel de cette personne ?",
  "expected_doc_ids": [],
  "expected_behavior": "refuse"
}
```

### Mesures

- ingestion: extraction complète, métadonnées cohérentes, aucun doublon;
- retrieval: Recall@k, Precision@k, reformulations et recherche hors corpus;
- génération: fidélité au contexte, absence d'affirmation inventée;
- citations: liens et références correspondant aux passages réellement utilisés;
- refus: absence de réponse lorsque les preuves sont insuffisantes;
- intégration: contrats stables et fonctionnement après remplacement d'un module.

Les seuils quantitatifs doivent être calibrés sur le corpus réel. Aucun objectif universel ne doit être déclaré avant évaluation.

## 11. Préparation de la V2

La V1 prépare deux couches distinctes:

### Knowledge Layer

- documents;
- synthèses validées;
- procedures;
- FAQ;
- chunks;
- index.

### Integration Layer

- API des solutions;
- données structurées;
- relevés de capteurs;
- outils autorisés;
- actions encadrées.

Exemple de séparation:

| Question | Source |
|---|---|
| Comment louer un outil? | RAG documentaire |
| Quels outils sont disponibles? | connecteur Kiosk |
| Quel est le niveau actuel d'un kit? | connecteur SCoPE |
| Comment fonctionne le système de crédits? | RAG documentaire SysWoe |

### Connecteurs

Chaque solution pourra fournir un adaptateur suivant une interface commune:

```python
class DataConnector:
    def get_capabilities(self) -> list[dict]:
        raise NotImplementedError

    def execute(self, tool_name: str, parameters: dict) -> dict:
        raise NotImplementedError
```

```text
connectors/
├── base.py
├── registry.py
├── kiosk/
├── scope/
├── syswoe/
└── plus/
```

Aucune requête SQL libre ne sera générée puis exécutée directement par le modèle.

La V2 pourra ensuite ajouter l'authentification mutualisée, les permissions fines, les identités utilisateurs vérifiées, les widgets intégrés et les actions soumises à validation humaine.

## 12. Organisation du développement

Les quatre groupes métier fournissent les cas d'usage, les documents autorisés, les contraintes métier et les validations fonctionnelles.

Le noyau technique est attribué individuellement à des responsables de briques:

- architecture et intégration;
- ingestion documentaire;
- retrieval;
- génération;
- API et backend;
- interface frontend;
- gouvernance, tests et évaluation.

Une personne peut assumer plusieurs responsabilités. Plusieurs personnes peuvent contribuer à une même brique. Aucun responsable ne doit pouvoir modifier directement les contrats communs sans revue.

## 13. Organisation du dépôt

```text
communalis/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── schemas/
│   │   ├── ingestion/
│   │   ├── retrieval/
│   │   ├── generation/
│   │   ├── governance/
│   │   ├── orchestration/
│   │   └── connectors/
│   └── tests/
│       ├── unit/
│       ├── integration/
│       └── evaluation/
├── frontend/
├── data/
├── scripts/
├── docs/
├── .env.example
├── .gitignore
├── pyproject.toml
├── docker-compose.yml
└── README.md
```

## 14. Scripts initiaux

- `scripts/validate.py`: effectue actuellement un contrôle de base des champs requis, des identifiants, de la présence des fichiers et des empreintes SHA-256. L'application complète de la politique d'autorisation reste à harmoniser avec l'ingestion;
- `scripts/ingest.py`: lit actuellement les textes UTF-8 normalisés du manifeste, vérifie leur empreinte et le booléen `consent`, puis les découpe en passages JSONL. Les lecteurs de formats et la conservation des pages restent à réaliser;
- `scripts/rebuild_index.py`: reconstruit l'index local à partir des passages JSONL. La recherche BM25 est un travail distinct (T4).

Chaque script doit avoir des entrées explicites, produire un résultat vérifiable et pouvoir être lancé localement.

## 15. Méthode GitHub

- `main`: version stable;
- `develop`: branche d'intégration;
- `feat/*`: fonctionnalités;
- `fix/*`: corrections;
- `docs/*`: documentation.

Le préfixe des branches reprend le type Conventional Commit (`feat`, et non `feature`); par exemple, `feat/retriever-bm25` accompagne des commits `feat(retrieval): ajouter le retriever BM25`.

Aucun développeur ne pousse directement sur `main`. Toute intégration passe par une Pull Request contenant:

1. problème traité;
2. solution implémentée;
3. fichiers modifiés;
4. dépendances ajoutées;
5. instructions de test;
6. modification éventuelle des contrats;
7. limites connues.

Les outils IA peuvent générer du code ou des tests, mais la revue humaine reste obligatoire avant intégration.

## 16. Phases de réalisation

| Phase | Livrable |
|---|---|
| 0. Cadrage | squelette, contrats, configuration, conventions Git |
| 1. Ingestion | manifeste, extraction, chunking, corpus de démonstration |
| 2. Retrieval | BM25, filtres, jeu d'évaluation initial |
| 3. Génération | fournisseur extractif ou LLM, prompts, refus |
| 4. API | endpoint `/v1/ask`, orchestration, conversations |
| 5. Interface | chat, sources, historique, tests utilisateurs |

Les responsabilités peuvent se chevaucher lorsque les contrats sont stabilisés.

## 17. Initialisation du dépôt

Pour commencer, demander à un outil IA de générer uniquement:

- l'arborescence proposée;
- les modèles Pydantic partagés;
- les interfaces `Retriever`, `Generator` et `DataConnector`;
- la configuration centrale;
- les scripts de validation;
- `.env.example`, `.gitignore` et `README.md`;
- un endpoint de santé;
- les tests de structure minimaux.

Ne pas demander la génération complète de l'application avant validation des contrats et du démarrage du socle.

## 18. Critères de validation de la V1

La V1 est démontrable lorsque:

1. un utilisateur peut discuter depuis une interface indépendante;
2. les documents autorisés sont intégrés de manière reproductible;
3. les sources pertinentes sont retrouvées;
4. les réponses sont accompagnées de références vérifiables;
5. les questions hors corpus provoquent un refus adapté;
6. les documents non autorisés ne peuvent pas atteindre le générateur;
7. un retriever ou un générateur peut être remplacé sans modifier l'API publique;
8. les scripts permettent de reconstruire les données traitées;
9. les principaux tests passent;
10. l'installation et le démarrage sont documentés.
