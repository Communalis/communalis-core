"""Decoupage de texte normalise en passages indexables et tracables."""

from collections.abc import Sequence
from dataclasses import dataclass
import re

from backend.app.schemas.contracts import Passage

DEFAULT_CHUNK_SIZE = 800
DEFAULT_CHUNK_OVERLAP = 120

_HORIZONTAL_WS_RE = re.compile(r"[^\S\n]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")


def _is_valid_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True, slots=True)
class ChunkingConfig:
    """Regles explicites de taille et de chevauchement des passages."""

    chunk_size: int = DEFAULT_CHUNK_SIZE
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP

    def __post_init__(self) -> None:
        if not _is_valid_int(self.chunk_size) or self.chunk_size <= 0:
            raise ValueError("chunk_size doit etre un entier strictement positif")
        if not _is_valid_int(self.chunk_overlap) or self.chunk_overlap < 0:
            raise ValueError("chunk_overlap doit etre un entier positif ou nul")
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap doit etre strictement inferieur a chunk_size")


def normalize_text(text: str) -> str:
    """Normalise les fins de ligne et espaces sans alterer la structure paragraphe."""
    if not isinstance(text, str):
        raise TypeError("text doit etre une chaine de caracteres")

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [_HORIZONTAL_WS_RE.sub(" ", line).strip() for line in normalized.split("\n")]
    joined = "\n".join(lines)
    return _MULTI_NEWLINE_RE.sub("\n\n", joined).strip()


def _find_split_end(text: str, start: int, max_end: int, min_end: int) -> int:
    """Choisit une borne de fin naturelle sans compromettre la progression."""
    if max_end >= len(text):
        return len(text)
    if text[max_end].isspace():
        return max_end

    window = text[start:max_end]
    min_offset = min_end - start

    for separator in ("\n\n", "\n", ". ", "? ", "! ", " "):
        offset = window.rfind(separator)
        if offset > min_offset:
            end_offset = offset + (1 if separator in (". ", "? ", "! ") else 0)
            if start + end_offset > min_end:
                return start + end_offset

    return max_end


def _advance_start(text: str, prev_start: int, end: int, chunk_overlap: int) -> int:
    """Calcule le debut du passage suivant avec chevauchement propre."""
    if chunk_overlap == 0:
        next_start = end
    else:
        next_start = max(prev_start + 1, end - chunk_overlap)
        # Aligner sur le debut du mot suivant si la coupe tombe dans un mot.
        if next_start > 0 and not text[next_start - 1].isspace() and not text[next_start].isspace():
            space_pos = text.find(" ", next_start, end)
            newline_pos = text.find("\n", next_start, end)
            candidates = [pos for pos in (space_pos, newline_pos) if pos != -1]
            if candidates:
                aligned = min(candidates) + 1
                if aligned < end:
                    next_start = aligned

    while next_start < len(text) and text[next_start].isspace():
        next_start += 1
    return next_start


def split_text(
    text: str,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    """Decoupe un texte en segments non vides selon la taille et le chevauchement."""
    config = ChunkingConfig(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    normalized = normalize_text(text)
    if not normalized:
        return []
    if len(normalized) <= config.chunk_size:
        return [normalized]

    chunks: list[str] = []
    start = 0
    total_len = len(normalized)

    while start < total_len:
        max_end = min(start + config.chunk_size, total_len)
        # Garantir end - chunk_overlap > start apres decoupe.
        min_end = start + config.chunk_overlap
        end = _find_split_end(normalized, start, max_end, min_end)
        segment = normalized[start:end].strip()
        if segment:
            chunks.append(segment)
        if end >= total_len:
            break
        start = _advance_start(normalized, start, end, config.chunk_overlap)

    return chunks


def chunk_text(
    text: str,
    *,
    doc_id: str,
    title: str,
    solution: str,
    page: int | None = None,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    start_index: int = 1,
) -> list[Passage]:
    """Transforme un texte en passages `Passage` tracables avec metadonnees."""
    if not _is_valid_int(start_index) or start_index < 1:
        raise ValueError("start_index doit etre un entier >= 1")

    segments = split_text(text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    clean_doc_id = doc_id.strip() if isinstance(doc_id, str) else ""
    if not segments:
        # Valider les metadonnees meme si le texte est vide.
        Passage(
            chunk_id=f"{clean_doc_id}-chunk-{start_index:02d}" if clean_doc_id else "",
            doc_id=doc_id,
            title=title,
            solution=solution,
            content="placeholder",
            page=page,
        )
        return []

    return [
        Passage(
            chunk_id=f"{clean_doc_id}-chunk-{index:02d}",
            doc_id=clean_doc_id,
            title=title,
            solution=solution,
            content=segment,
            page=page,
        )
        for index, segment in enumerate(segments, start=start_index)
    ]


def chunk_pages(
    pages: Sequence[tuple[int | None, str]],
    *,
    doc_id: str,
    title: str,
    solution: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[Passage]:
    """Decoupe une suite de `(page, texte)` en conservant des `chunk_id` uniques."""
    passages: list[Passage] = []
    next_index = 1

    for page, page_text in pages:
        page_passages = chunk_text(
            page_text,
            doc_id=doc_id,
            title=title,
            solution=solution,
            page=page,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            start_index=next_index,
        )
        passages.extend(page_passages)
        next_index += len(page_passages)

    return passages
