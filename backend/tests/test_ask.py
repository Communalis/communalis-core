from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from backend.app.main import app
from backend.app.retrieval.index_store import save_index
from backend.app.schemas.contracts import Passage

client = TestClient(app)


def _seed_synthetic_index(index_path: Path) -> Path:
    passages = [
        Passage(
            chunk_id="synth-alpha-01-chunk-01",
            doc_id="synth-alpha-01",
            title="Guide synthetique alpha",
            solution="solution-alpha",
            content="Procedure synthetique d'ouverture du portail et verification du badge.",
            page=2,
        ),
        Passage(
            chunk_id="synth-beta-01-chunk-01",
            doc_id="synth-beta-01",
            title="Manuel synthetique beta",
            solution="solution-beta",
            content="Controle hebdomadaire avec capteur thermique et journal technique.",
            page=5,
        ),
    ]
    save_index(passages, index_path)
    return index_path


def test_ask_refuses_without_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("COMMUNALIS_INDEX_PATH", str(tmp_path / "absent-index.json"))

    response = client.post(
        "/v1/ask",
        json={"question": "Quels sont les services disponibles?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["answerable"] is False
    assert body["sources"] == []
    assert body["retriever"] == "empty"
    assert body["answer"]


def test_ask_returns_sourced_answer_with_bm25_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    index_path = _seed_synthetic_index(tmp_path / "index.json")
    monkeypatch.setenv("COMMUNALIS_INDEX_PATH", str(index_path))

    response = client.post(
        "/v1/ask",
        json={"question": "Comment verifier le badge du portail ?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["answerable"] is True
    assert body["retriever"] == "bm25"
    assert body["generator"] == "extractive"
    assert "badge" in body["answer"].lower()
    assert len(body["sources"]) == 1
    assert body["sources"][0]["doc_id"] == "synth-alpha-01"
    assert body["sources"][0]["page"] == 2
    assert body["sources"][0]["title"] == "Guide synthetique alpha"


def test_ask_refuses_when_bm25_finds_no_matching_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    index_path = _seed_synthetic_index(tmp_path / "index.json")
    monkeypatch.setenv("COMMUNALIS_INDEX_PATH", str(index_path))

    response = client.post(
        "/v1/ask",
        json={"question": "Information hors corpus inexistant_xyz ?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["answerable"] is False
    assert body["sources"] == []
    assert body["retriever"] == "bm25"


def test_ask_respects_solution_scope_and_refuses_out_of_scope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    index_path = _seed_synthetic_index(tmp_path / "index.json")
    monkeypatch.setenv("COMMUNALIS_INDEX_PATH", str(index_path))

    blocked = client.post(
        "/v1/ask",
        json={
            "question": "verification badge portail",
            "scope": "solution",
            "solutions": ["solution-beta"],
        },
    )
    assert blocked.status_code == 200
    blocked_body = blocked.json()
    assert blocked_body["answerable"] is False
    assert blocked_body["sources"] == []

    allowed = client.post(
        "/v1/ask",
        json={
            "question": "verification badge portail",
            "scope": "solution",
            "solutions": ["solution-alpha"],
        },
    )
    assert allowed.status_code == 200
    allowed_body = allowed.json()
    assert allowed_body["answerable"] is True
    assert [src["doc_id"] for src in allowed_body["sources"]] == ["synth-alpha-01"]


def test_ask_refuses_safely_when_index_is_corrupted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    corrupted = tmp_path / "corrupted.json"
    corrupted.write_text("{json-corrompu", encoding="utf-8")
    monkeypatch.setenv("COMMUNALIS_INDEX_PATH", str(corrupted))

    response = client.post(
        "/v1/ask",
        json={"question": "Question quelconque ?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["answerable"] is False
    assert body["sources"] == []
    assert body["retriever"] == "empty"


def test_ask_openapi_exposes_no_internal_dependency_parameters() -> None:
    schema = app.openapi()
    post_ask = schema["paths"]["/v1/ask"]["post"]
    assert post_ask.get("parameters", []) == []
