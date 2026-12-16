"""Commande CLI de reconstruction de l'index local de retrieval."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.retrieval.index_store import (
    DEFAULT_INDEX_PATH,
    DEFAULT_PROCESSED_PATH,
    IndexStoreError,
    rebuild_index,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Reconstruit l'index local a partir des passages normalises.",
    )
    parser.add_argument(
        "-i",
        "--input",
        dest="source_path",
        type=Path,
        default=DEFAULT_PROCESSED_PATH,
        help="Chemin du fichier JSONL ou du dossier contenant les passages normalises.",
    )
    parser.add_argument(
        "-o",
        "--output",
        dest="index_path",
        type=Path,
        default=DEFAULT_INDEX_PATH,
        help="Chemin du fichier d'index local a ecrire.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Reecrit l'index meme si l'empreinte du corpus est identique.",
    )
    parser.add_argument(
        "--allow-empty",
        action="store_true",
        help="Autorise la creation d'un index vide si aucun passage n'est present.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        result = rebuild_index(
            source_path=args.source_path,
            index_path=args.index_path,
            force=args.force,
            allow_empty=args.allow_empty,
        )
    except IndexStoreError as exc:
        print(f"Erreur de reconstruction d'index: {exc}", file=sys.stderr)
        return 1

    status = "reconstruit" if result.rebuilt else "deja a jour"
    print(
        f"Index {status} ({result.index_path}): "
        f"{result.index.passage_count} passages, sha256={result.index.corpus_sha256}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
