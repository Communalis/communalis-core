from uuid import uuid4

from backend.app.governance.refusal import insufficient_evidence
from backend.app.schemas.contracts import AskRequest, AskResponse


class Orchestrator:
    def __init__(self, retriever, generator) -> None:
        self.retriever = retriever
        self.generator = generator

    def run(
        self,
        request: AskRequest,
        *,
        messages: list[dict[str, str]] | None = None,
    ) -> AskResponse:
        trace_id = str(uuid4())
        results = self.retriever.search(
            request.question,
            scope=request.scope,
            solutions=request.solutions,
            k=4,
        )

        if insufficient_evidence(results):
            return AskResponse(
                answer="Je ne dispose pas d'informations autorisées suffisantes pour répondre.",
                answerable=False,
                sources=[],
                retriever=self.retriever.name,
                generator=self.generator.name,
                trace_id=trace_id,
            )

        answer = self.generator.generate(
            messages=messages or [{"role": "user", "content": request.question}],
            context=results,
        )
        sources = [
            {
                "doc_id": result.doc_id,
                "title": result.doc_id,
                "page": result.page,
            }
            for result in results
        ]
        return AskResponse(
            answer=answer,
            answerable=True,
            sources=sources,
            retriever=self.retriever.name,
            generator=self.generator.name,
            trace_id=trace_id,
        )
