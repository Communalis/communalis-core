from backend.app.schemas.contracts import RetrievalResult


class BM25Retriever:
    name = "bm25"

    def __init__(self, chunks: list[dict] | None = None) -> None:
        self._chunks = chunks or []

    def search(
        self,
        query: str,
        *,
        scope: str,
        solutions: list[str] | None,
        k: int,
    ) -> list[RetrievalResult]:
        raise NotImplementedError("BM25 index construction is not initialized")
