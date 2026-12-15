from typing import Protocol

from backend.app.schemas.contracts import RetrievalResult


class Retriever(Protocol):
    def search(
        self,
        query: str,
        *,
        scope: str,
        solutions: list[str] | None,
        k: int,
    ) -> list[RetrievalResult]: ...
