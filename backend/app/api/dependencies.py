from backend.app.generation.extractive import ExtractiveGenerator
from backend.app.orchestration.pipeline import Orchestrator
from backend.app.retrieval.empty import EmptyRetriever


def get_orchestrator() -> Orchestrator:
    return Orchestrator(
        retriever=EmptyRetriever(),
        generator=ExtractiveGenerator(),
    )
