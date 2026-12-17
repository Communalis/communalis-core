from fastapi.testclient import TestClient

from backend.app.api.dependencies import get_orchestrator
from backend.app.main import app
from backend.app.schemas.contracts import RetrievalResult
from backend.app.orchestration.pipeline import Orchestrator


class RecordingGenerator:
    name = "recording"

    def __init__(self) -> None:
        self.calls: list[list[dict[str, str]]] = []

    def generate(self, messages, context) -> str:
        self.calls.append([dict(message) for message in messages])
        return "Réponse synthétique sourcée."


class SyntheticRetriever:
    name = "synthetic"

    def search(self, query, *, scope, solutions, k):
        return [
            RetrievalResult(
                chunk_id="synthetic-chunk-01",
                doc_id="synthetic-doc-01",
                title="Document synthétique",
                solution="solution-test",
                content="Contenu documentaire synthétique.",
                page=1,
                score=1.0,
            )
        ]


def test_ask_creates_conversation_and_persists_transcript(api_client: TestClient) -> None:
    response = api_client.post("/v1/ask", json={"question": "Question synthétique"})

    assert response.status_code == 200
    body = response.json()
    conversation_id = body["conversation_id"]
    assert conversation_id

    transcript = api_client.get(f"/v1/conversations/{conversation_id}")
    assert transcript.status_code == 200
    messages = transcript.json()["messages"]
    assert [(message["role"], message["content"]) for message in messages] == [
        ("user", "Question synthétique"),
        ("assistant", body["answer"]),
    ]


def test_ask_passes_only_last_ten_previous_messages_plus_current_question(
    api_client: TestClient,
) -> None:
    generator = RecordingGenerator()
    orchestrator = Orchestrator(SyntheticRetriever(), generator)
    app.dependency_overrides[get_orchestrator] = lambda: orchestrator
    try:
        first = api_client.post("/v1/ask", json={"question": "Question 1"})
        conversation_id = first.json()["conversation_id"]
        for number in range(2, 8):
            response = api_client.post(
                "/v1/ask",
                json={"question": f"Question {number}", "conversation_id": conversation_id},
            )
            assert response.status_code == 200

        last_context = generator.calls[-1]
        assert len(last_context) == 11
        assert last_context[0] == {"role": "user", "content": "Question 2"}
        assert last_context[-1] == {"role": "user", "content": "Question 7"}
        assert all(message["role"] in {"user", "assistant"} for message in last_context)
    finally:
        app.dependency_overrides.pop(get_orchestrator, None)
