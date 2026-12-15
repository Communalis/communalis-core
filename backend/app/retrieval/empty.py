from backend.app.schemas.contracts import RetrievalResult


class EmptyRetriever:
    name = "empty"

    def search(
        self,
        query: str,
        *,
        scope: str,
        solutions: list[str] | None,
        k: int,
    ) -> list[RetrievalResult]:
        return []
