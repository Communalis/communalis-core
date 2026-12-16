"""Dependances FastAPI pour l'orchestrateur et les composants de retrieval."""

from functools import lru_cache
import logging
import os
from pathlib import Path

from backend.app.generation.extractive import ExtractiveGenerator
from backend.app.orchestration.pipeline import Orchestrator
from backend.app.retrieval.base import Retriever
from backend.app.retrieval.bm25 import BM25Retriever
from backend.app.retrieval.empty import EmptyRetriever
from backend.app.retrieval.index_store import (
    DEFAULT_INDEX_PATH,
    IndexNotFoundError,
    IndexStoreError,
)

logger = logging.getLogger(__name__)


def resolve_index_path() -> Path:
    """Retourne le chemin configure pour l'index local, ou le chemin par defaut."""
    configured = os.getenv("COMMUNALIS_INDEX_PATH", "").strip()
    return Path(configured) if configured else DEFAULT_INDEX_PATH


@lru_cache(maxsize=4)
def _load_cached_bm25(index_path: str, mtime_ns: int, file_size: int) -> BM25Retriever:
    del mtime_ns, file_size  # Parametres servant uniquement a invalider le cache.
    return BM25Retriever.from_index_file(index_path)


def get_retriever(index_path: Path | str | None = None) -> Retriever:
    """Charge `BM25Retriever` si un index valide existe, sinon `EmptyRetriever`."""
    target = Path(index_path) if index_path is not None else resolve_index_path()
    try:
        stat = target.stat()
    except OSError:
        return EmptyRetriever()

    if not target.is_file():
        logger.warning("Le chemin d'index n'est pas un fichier exploitable: %s", target)
        return EmptyRetriever()

    try:
        return _load_cached_bm25(str(target.resolve()), stat.st_mtime_ns, stat.st_size)
    except IndexNotFoundError:
        return EmptyRetriever()
    except IndexStoreError as exc:
        logger.warning("Index local invalide (%s), repli sur EmptyRetriever: %s", target, exc)
        return EmptyRetriever()


def get_orchestrator() -> Orchestrator:
    """Construit l'orchestrateur pour le endpoint `/v1/ask`."""
    return Orchestrator(
        retriever=get_retriever(),
        generator=ExtractiveGenerator(),
    )
