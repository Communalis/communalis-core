"""Transforme des documents autorises en passages JSONL."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Sequence

from pydantic import ValidationError

from backend.app.ingestion.chunking import chunk_pages
from backend.app.ingestion.models import DocumentManifestEntry
from backend.app.ingestion.readers import DocumentReadError, read_document
from backend.app.schemas.contracts import Passage


class IngestionError(ValueError):
    """Erreur explicite dans le manifeste ou les donnees d'entree."""


def _resolve_inside(root: Path, relative_path: str, *, line_number: int) -> Path:
    candidate = (root / relative_path).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise IngestionError(
            f"Ligne {line_number}: chemin hors de la racine autorisee: {relative_path}"
        ) from exc
    return candidate


def ingest_manifest(
    manifest_path: Path,
    *,
    root: Path,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
) -> list[Passage]:
    """Valide le manifeste, puis extrait et decoupe les documents autorises.

    Le champ ``consent`` doit etre strictement ``true``. Le chemin du fichier
    est relatif a ``root`` et le SHA-256 doit correspondre au contenu lu. Les
    entrees avec ``consent=false`` sont rejetees; aucun document n'est ignore
    silencieusement.
    """
    root = root.resolve()
    manifest_path = manifest_path.resolve()
    if not manifest_path.is_file():
        raise IngestionError(f"Manifeste absent: {manifest_path}")

    passages: list[Passage] = []
    seen_doc_ids: set[str] = set()
    for line_number, raw_line in enumerate(
        manifest_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not raw_line.strip():
            continue
        try:
            raw_entry = json.loads(raw_line)
        except json.JSONDecodeError as exc:
            raise IngestionError(f"Ligne {line_number}: JSON invalide: {exc.msg}") from exc
        if not isinstance(raw_entry, dict):
            raise IngestionError(f"Ligne {line_number}: une entree doit etre un objet JSON")
        try:
            entry = DocumentManifestEntry.model_validate(raw_entry)
        except ValidationError as exc:
            raise IngestionError(f"Ligne {line_number}: manifeste invalide: {exc}") from exc
        if raw_entry.get("consent") is not True:
            raise IngestionError(
                f"Ligne {line_number}: consentement doit etre le booleen true"
            )

        if entry.doc_id in seen_doc_ids:
            raise IngestionError(f"Ligne {line_number}: doc_id duplique: {entry.doc_id}")
        seen_doc_ids.add(entry.doc_id)
        if entry.consent is not True:
            raise IngestionError(
                f"Ligne {line_number} ({entry.doc_id}): consentement absent ou non valide"
            )

        document_path = _resolve_inside(root, entry.path, line_number=line_number)
        if not document_path.is_file():
            raise IngestionError(
                f"Ligne {line_number} ({entry.doc_id}): fichier absent: {entry.path}"
            )
        content_bytes = document_path.read_bytes()
        actual_hash = hashlib.sha256(content_bytes).hexdigest()
        if actual_hash != entry.sha256:
            raise IngestionError(
                f"Ligne {line_number} ({entry.doc_id}): empreinte SHA-256 incorrecte"
            )
        try:
            pages = read_document(document_path, content_bytes)
        except DocumentReadError as exc:
            raise IngestionError(
                f"Ligne {line_number} ({entry.doc_id}): extraction impossible: {exc}"
            ) from exc
        if not any(text.strip() for _, text in pages):
            raise IngestionError(f"Ligne {line_number} ({entry.doc_id}): texte vide")

        try:
            document_passages = chunk_pages(
                pages,
                doc_id=entry.doc_id,
                title=entry.title,
                solution=entry.solution,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            )
        except (TypeError, ValueError, ValidationError) as exc:
            raise IngestionError(
                f"Ligne {line_number} ({entry.doc_id}): impossible de decouper le texte: {exc}"
            ) from exc
        if not document_passages:
            raise IngestionError(f"Ligne {line_number} ({entry.doc_id}): aucun passage produit")
        passages.extend(document_passages)
    return passages


def write_passages(passages: Sequence[Passage], output_path: Path) -> None:
    """Ecrit les passages au format JSONL avec ordre et cles deterministes."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_name(f".{output_path.name}.tmp")
    try:
        with temporary_path.open("w", encoding="utf-8", newline="\n") as output:
            for passage in passages:
                output.write(
                    json.dumps(
                        passage.model_dump(mode="json"),
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    )
                    + "\n"
                )
        temporary_path.replace(output_path)
    finally:
        temporary_path.unlink(missing_ok=True)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Transforme un manifeste et des textes autorises en passages JSONL."
    )
    parser.add_argument("--manifest", type=Path, default=Path("data/manifest.jsonl"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, default=Path("data/processed/passages.jsonl"))
    parser.add_argument("--chunk-size", type=int, default=800)
    parser.add_argument("--chunk-overlap", type=int, default=120)
    args = parser.parse_args(argv)

    try:
        passages = ingest_manifest(
            args.manifest,
            root=args.root,
            chunk_size=args.chunk_size,
            chunk_overlap=args.chunk_overlap,
        )
        write_passages(passages, args.output)
    except (IngestionError, OSError, ValueError) as exc:
        parser.exit(2, f"Erreur d'ingestion: {exc}\n")
    print(f"{len(passages)} passage(s) ecrit(s) dans {args.output}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
