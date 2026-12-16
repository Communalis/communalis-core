"""Moteur de recherche BM25 deterministe sur passages indexes."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
import math
from pathlib import Path
import re
import unicodedata

from backend.app.retrieval.index_store import DEFAULT_INDEX_PATH, LocalIndex, load_index
from backend.app.schemas.contracts import Passage, RetrievalResult

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_VALID_SCOPES = frozenset({"ecosystem", "solution"})


def tokenize(text: str) -> list[str]:
    """Normalise les accents et decoupe le texte en termes alphanumeriques."""
    decomposed = unicodedata.normalize("NFKD", text)
    folded = "".join(char for char in decomposed if not unicodedata.combining(char))
    return _TOKEN_RE.findall(folded.casefold())


def _normalize_passages(
    passages: Sequence[Passage | dict] | LocalIndex | None,
) -> tuple[Passage, ...]:
    if passages is None:
        return ()
    raw_items = passages.passages if isinstance(passages, LocalIndex) else passages

    validated: list[Passage] = []
    seen_chunk_ids: set[str] = set()
    for item in raw_items:
        passage = item if isinstance(item, Passage) else Passage.model_validate(item)
        if passage.chunk_id in seen_chunk_ids:
            raise ValueError(f"chunk_id duplique dans le corpus BM25: {passage.chunk_id}")
        seen_chunk_ids.add(passage.chunk_id)
        validated.append(passage)
    return tuple(validated)


def _allowed_solutions(scope: str, solutions: list[str] | None) -> set[str] | None:
    """Retourne l'ensemble des solutions autorisees, ou None si tout l'ecosysteme est permis."""
    if scope not in _VALID_SCOPES:
        raise ValueError(f"Perimetre de recherche non supporte: {scope!r}")

    if solutions is None:
        if scope == "solution":
            return set()
        return None

    return {item.strip().casefold() for item in solutions if item.strip()}


class BM25Retriever:
    """Retriever BM25 en memoire avec filtrage par perimetre et solution."""

    name = "bm25"

    def __init__(
        self,
        passages: Sequence[Passage | dict] | LocalIndex | None = None,
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        if isinstance(k1, bool) or not isinstance(k1, (int, float)) or k1 <= 0:
            raise ValueError("k1 doit etre un nombre strictement positif")
        if isinstance(b, bool) or not isinstance(b, (int, float)) or not (0.0 <= b <= 1.0):
            raise ValueError("b doit etre compris entre 0.0 et 1.0")

        self.k1 = float(k1)
        self.b = float(b)
        self._passages = _normalize_passages(passages)
        self._doc_term_freqs: list[Counter[str]] = []
        self._doc_lengths: list[int] = []
        self._idf: dict[str, float] = {}
        self._avgdl = 0.0
        self._build_index()

    @classmethod
    def from_index_file(
        cls,
        index_path: Path | str = DEFAULT_INDEX_PATH,
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> BM25Retriever:
        """Construit un `BM25Retriever` a partir d'un index local valide."""
        local_index = load_index(index_path)
        return cls(local_index, k1=k1, b=b)

    def _build_index(self) -> None:
        if not self._passages:
            return

        doc_freq: Counter[str] = Counter()
        for passage in self._passages:
            tokens = tokenize(f"{passage.title}\n{passage.content}")
            term_counts = Counter(tokens)
            self._doc_term_freqs.append(term_counts)
            self._doc_lengths.append(len(tokens))
            doc_freq.update(term_counts.keys())

        total_docs = len(self._passages)
        total_length = sum(self._doc_lengths)
        self._avgdl = total_length / total_docs if total_docs else 0.0

        # Variante IDF >= 0 adaptee aussi aux petits corpus synthetiques.
        self._idf = {
            term: math.log(1.0 + (total_docs - freq + 0.5) / (freq + 0.5))
            for term, freq in doc_freq.items()
        }

    def _score_document(self, doc_index: int, query_tokens: list[str]) -> float:
        doc_len = self._doc_lengths[doc_index]
        if doc_len == 0 or self._avgdl == 0.0:
            return 0.0

        term_freqs = self._doc_term_freqs[doc_index]
        length_norm = 1.0 - self.b + self.b * (doc_len / self._avgdl)
        score = 0.0

        for term in query_tokens:
            idf = self._idf.get(term)
            if idf is None:
                continue
            tf = term_freqs.get(term, 0)
            if tf == 0:
                continue
            numerator = tf * (self.k1 + 1.0)
            denominator = tf + self.k1 * length_norm
            score += idf * (numerator / denominator)

        return score

    def search(
        self,
        query: str,
        *,
        scope: str = "ecosystem",
        solutions: list[str] | None = None,
        k: int = 4,
    ) -> list[RetrievalResult]:
        if isinstance(k, bool) or not isinstance(k, int) or k < 0:
            raise ValueError("k doit etre un entier positif ou nul")
        if not isinstance(query, str):
            raise TypeError("query doit etre une chaine de caracteres")

        allowed = _allowed_solutions(scope, solutions)
        if k == 0 or not self._passages:
            return []
        if allowed is not None and not allowed:
            return []

        query_tokens = tokenize(query)
        if not query_tokens:
            return []

        scored: list[tuple[float, Passage]] = []
        for idx, passage in enumerate(self._passages):
            if allowed is not None and passage.solution.casefold() not in allowed:
                continue
            score = self._score_document(idx, query_tokens)
            if score > 0.0:
                scored.append((score, passage))

        scored.sort(key=lambda item: (-item[0], item[1].doc_id, item[1].chunk_id))
        return [
            RetrievalResult(
                chunk_id=passage.chunk_id,
                doc_id=passage.doc_id,
                title=passage.title,
                solution=passage.solution,
                content=passage.content,
                page=passage.page,
                score=score,
            )
            for score, passage in scored[:k]
        ]
