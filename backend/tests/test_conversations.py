from uuid import UUID

from fastapi.testclient import TestClient

from backend.app.main import app



def test_create_resume_and_delete_conversation(api_client: TestClient) -> None:
    created = api_client.post("/v1/conversations")

    assert created.status_code == 201
    created_body = created.json()
    conversation_id = created_body["id"]
    UUID(conversation_id)
    assert created_body["messages"] == []

    asked = api_client.post(
        "/v1/ask",
        json={"question": "Question synthétique", "conversation_id": conversation_id},
    )
    assert asked.status_code == 200

    resumed = api_client.get(f"/v1/conversations/{conversation_id}")
    assert resumed.status_code == 200
    resumed_body = resumed.json()
    assert resumed_body["id"] == conversation_id
    assert [message["role"] for message in resumed_body["messages"]] == [
        "user",
        "assistant",
    ]

    deleted = api_client.delete(f"/v1/conversations/{conversation_id}")
    assert deleted.status_code == 204
    assert api_client.get(f"/v1/conversations/{conversation_id}").status_code == 404


def test_conversation_routes_return_not_found_for_unknown_id(api_client: TestClient) -> None:
    missing_id = "52d6fb4e-90da-44da-817a-81518ef39ab8"

    assert api_client.get(f"/v1/conversations/{missing_id}").status_code == 404
    assert api_client.delete(f"/v1/conversations/{missing_id}").status_code == 404
    assert api_client.post(
        "/v1/ask",
        json={"question": "Question synthétique", "conversation_id": missing_id},
    ).status_code == 404


def test_conversation_routes_validate_uuid(api_client: TestClient) -> None:
    assert api_client.get("/v1/conversations/not-a-uuid").status_code == 422
    assert api_client.delete("/v1/conversations/not-a-uuid").status_code == 422
