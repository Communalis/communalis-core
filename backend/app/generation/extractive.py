from backend.app.schemas.contracts import RetrievalResult


class ExtractiveGenerator:
    name = "extractive"

    def generate(
        self,
        messages: list[dict],
        context: list[RetrievalResult],
    ) -> str:
        if not context:
            raise ValueError("Extractive generation requires retrieval context")

        passages = [result.content.strip() for result in context if result.content.strip()]
        return " ".join(passages[:3])
