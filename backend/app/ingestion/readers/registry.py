from pathlib import Path

from backend.app.ingestion.readers.base import (
    DocumentReader,
    PageText,
    UnsupportedDocumentFormatError,
)
from backend.app.ingestion.readers.pdf import PdfTextReader
from backend.app.ingestion.readers.text import Utf8TextReader

_TEXT_READER = Utf8TextReader()
_READERS_BY_EXTENSION: dict[str, DocumentReader] = {
    ".md": _TEXT_READER,
    ".txt": _TEXT_READER,
    ".pdf": PdfTextReader(),
}


def read_document(path: Path | str, content: bytes) -> list[PageText]:
    extension = Path(path).suffix.lower()
    reader = _READERS_BY_EXTENSION.get(extension)
    if reader is None:
        raise UnsupportedDocumentFormatError(
            f"Extension de document non prise en charge: {extension or '(aucune)'}"
        )
    return reader.read(content)
