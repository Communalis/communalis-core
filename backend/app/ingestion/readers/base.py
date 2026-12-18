from typing import Protocol, TypeAlias


PageText: TypeAlias = tuple[int | None, str]


class DocumentReadError(ValueError):
    """Erreur explicite lors de l'extraction d'un document."""


class UnsupportedDocumentFormatError(DocumentReadError):
    """Extension de document non prise en charge."""


class DocumentReader(Protocol):
    def read(self, content: bytes) -> list[PageText]: ...
