"""Stockage d'index local reproductible pour les passages documentaires."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import tempfile

from pydantic import ValidationError

from backend.app.schemas.contracts import Passage

INDEX_SCHEMA_VERSION = 1
DEFAULT_PROCESSED_PATH = Path("data/processed/passages.jsonl")
DEFAULT_INDEX_PATH = Path("data/index/index.json")


class IndexStoreError(Exception):
    """Erreur de base du stockage d'index local."""


class IndexNotFoundError(IndexStoreError, FileNotFoundError):
    """Source de passages ou fichier d'index absent."""


class IndexValidationError(IndexStoreError, ValueError):
    """Erreur de format, de schema ou d'integrite sur les passages ou l'index."""


@dataclass(frozen=True, slots=True)
class LocalIndex:
    """Representation validee et reproductible de l'index local."""

    schema_version: int
    corpus_sha256: str
    passage_count: int
    passages: tuple[Passage, ...]


@dataclass(frozen=True, slots=True)
class RebuildResult:
    """Compte-rendu d'une operation de reconstruction d'index."""

    index: LocalIndex
    index_path: Path
    rebuilt: bool


def _validate_passages(
    passages: Iterable[Passage | dict],
    *,
    allow_empty: bool = False,
    sort_items: bool = True,
) -> tuple[Passage, ...]:
    """Valide, deduplique sur `chunk_id` et trie optionnellement les passages."""
    validated: list[Passage] = []
    seen_chunk_ids: set[str] = set()

    for idx, item in enumerate(passages, start=1):
        try:
            passage = item if isinstance(item, Passage) else Passage.model_validate(item)
        except ValidationError as exc:
            raise IndexValidationError(f"Passage #{idx} invalide: {exc}") from exc

        if passage.chunk_id in seen_chunk_ids:
            raise IndexValidationError(f"chunk_id duplique detecte: {passage.chunk_id}")
        seen_chunk_ids.add(passage.chunk_id)
        validated.append(passage)

    if not validated and not allow_empty:
        raise IndexValidationError("Aucun passage valide a indexer")

    if sort_items:
        validated.sort(key=lambda passage: (passage.doc_id, passage.chunk_id))
    return tuple(validated)


def compute_corpus_sha256(passages: Sequence[Passage]) -> str:
    """Calcule une empreinte SHA-256 deterministe d'une liste ordonnee de passages."""
    payload = [passage.model_dump() for passage in passages]
    canonical_json = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


def _resolve_jsonl_files(source_path: Path) -> list[Path]:
    if not source_path.exists():
        raise IndexNotFoundError(f"Source de passages introuvable: {source_path}")
    if source_path.is_file():
        return [source_path]
    if source_path.is_dir():
        files = sorted(path for path in source_path.iterdir() if path.is_file() and path.suffix == ".jsonl")
        if not files:
            raise IndexValidationError(f"Aucun fichier .jsonl trouve dans {source_path}")
        return files
    raise IndexValidationError(f"Type de source non supporte: {source_path}")


def load_passages(
    source_path: Path | str = DEFAULT_PROCESSED_PATH,
    *,
    allow_empty: bool = False,
) -> list[Passage]:
    """Charge et valide des passages depuis un fichier JSONL ou un dossier de fichiers JSONL."""
    path = Path(source_path)
    files = _resolve_jsonl_files(path)
    raw_items: list[dict] = []

    for jsonl_file in files:
        try:
            content = jsonl_file.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise IndexValidationError(f"Lecture impossible pour {jsonl_file}: {exc}") from exc

        for line_number, line in enumerate(content.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise IndexValidationError(
                    f"{jsonl_file}:{line_number}: JSON invalide ({exc})"
                ) from exc
            if not isinstance(parsed, dict):
                raise IndexValidationError(
                    f"{jsonl_file}:{line_number}: chaque ligne doit etre un objet JSON"
                )
            raw_items.append(parsed)

    return list(_validate_passages(raw_items, allow_empty=allow_empty))


def save_index(
    passages: Iterable[Passage | dict],
    index_path: Path | str = DEFAULT_INDEX_PATH,
    *,
    allow_empty: bool = False,
) -> LocalIndex:
    """Valide et ecrit l'index local de maniere atomique et reproductible."""
    target = Path(index_path)
    if target.exists() and target.is_dir():
        raise IndexValidationError(f"Le chemin d'index cible est un dossier: {target}")

    ordered = _validate_passages(passages, allow_empty=allow_empty)
    corpus_sha256 = compute_corpus_sha256(ordered)
    index = LocalIndex(
        schema_version=INDEX_SCHEMA_VERSION,
        corpus_sha256=corpus_sha256,
        passage_count=len(ordered),
        passages=ordered,
    )

    serialized = json.dumps(
        {
            "schema_version": index.schema_version,
            "corpus_sha256": index.corpus_sha256,
            "passage_count": index.passage_count,
            "passages": [passage.model_dump() for passage in index.passages],
        },
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
    ) + "\n"

    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".index-", suffix=".tmp", dir=target.parent)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(serialized)
        tmp_path.replace(target)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    return index


def load_index(index_path: Path | str = DEFAULT_INDEX_PATH) -> LocalIndex:
    """Charge un index local et controle son schema, ses passages et son empreinte."""
    target = Path(index_path)
    if not target.exists():
        raise IndexNotFoundError(f"Index introuvable: {target}")
    if not target.is_file():
        raise IndexValidationError(f"Le chemin d'index n'est pas un fichier: {target}")

    try:
        raw_text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise IndexValidationError(f"Lecture impossible pour l'index {target}: {exc}") from exc

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise IndexValidationError(f"Index JSON invalide ({target}): {exc}") from exc

    if not isinstance(data, dict):
        raise IndexValidationError("L'index doit contenir un objet JSON racine")

    required_keys = {"schema_version", "corpus_sha256", "passage_count", "passages"}
    missing = required_keys - data.keys()
    if missing:
        raise IndexValidationError(
            f"Champs manquants dans l'index: {', '.join(sorted(missing))}"
        )

    schema_version = data["schema_version"]
    if isinstance(schema_version, bool) or schema_version != INDEX_SCHEMA_VERSION:
        raise IndexValidationError(f"Version d'index non supportee: {schema_version!r}")

    raw_passages = data["passages"]
    if not isinstance(raw_passages, list):
        raise IndexValidationError("Le champ 'passages' de l'index doit etre une liste")

    passage_count = data["passage_count"]
    if isinstance(passage_count, bool) or not isinstance(passage_count, int):
        raise IndexValidationError("Le champ 'passage_count' doit etre un entier")

    loaded_passages = _validate_passages(raw_passages, allow_empty=True, sort_items=False)
    if passage_count != len(loaded_passages):
        raise IndexValidationError(
            f"Incoherence de comptage dans l'index: attendu {passage_count}, trouve {len(loaded_passages)}"
        )

    expected_sha256 = compute_corpus_sha256(loaded_passages)
    if data["corpus_sha256"] != expected_sha256:
        raise IndexValidationError("Empreinte corpus_sha256 invalide: index corrompu")

    return LocalIndex(
        schema_version=schema_version,
        corpus_sha256=expected_sha256,
        passage_count=len(loaded_passages),
        passages=loaded_passages,
    )


def rebuild_index(
    source_path: Path | str = DEFAULT_PROCESSED_PATH,
    index_path: Path | str = DEFAULT_INDEX_PATH,
    *,
    force: bool = False,
    allow_empty: bool = False,
) -> RebuildResult:
    """Reconstruit l'index local a partir des passages normalises."""
    target = Path(index_path)
    passages = load_passages(source_path, allow_empty=allow_empty)
    desired_sha256 = compute_corpus_sha256(passages)

    if not force and target.exists():
        try:
            existing = load_index(target)
        except IndexStoreError:
            existing = None
        if existing is not None and existing.corpus_sha256 == desired_sha256:
            return RebuildResult(index=existing, index_path=target, rebuilt=False)

    rebuilt_index = save_index(passages, target, allow_empty=allow_empty)
    return RebuildResult(index=rebuilt_index, index_path=target, rebuilt=True)
