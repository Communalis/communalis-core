from typing import Protocol

from backend.app.schemas.contracts import RetrievalResult


class Generator(Protocol):
    def generate(
        self,
        messages: list[dict],
        context: list[RetrievalResult],
    ) -> str: ...
