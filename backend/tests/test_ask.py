from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)


def test_ask_refuses_without_sources() -> None:
    response = client.post(
        "/v1/ask",
        json={"question": "Quels sont les services disponibles?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["answerable"] is False
    assert body["sources"] == []
    assert body["retriever"] == "empty"
