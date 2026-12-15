import math

import pytest
from pydantic import ValidationError

from backend.app.schemas.contracts import (
    AskRequest,
    AskResponse,
    Passage,
    RetrievalResult,
    Source,
)


def test_passage_accepts_valid_synthetic_data() -> None:
    passage = Passage(
        chunk_id="  synth-doc-001-chunk-01  ",
        doc_id="synth-doc-001",
        title="Document synthetique de reference",
        solution="solution-alpha",
        content="Contenu synthetique d'un passage indexable.",
        page=1,
    )

    assert passage.chunk_id == "synth-doc-001-chunk-01"
    assert passage.doc_id == "synth-doc-001"
    assert passage.title == "Document synthetique de reference"
    assert passage.solution == "solution-alpha"
    assert passage.content == "Contenu synthetique d'un passage indexable."
    assert passage.page == 1


def test_passage_allows_missing_page_for_unpaginated_formats() -> None:
    passage = Passage(
        chunk_id="synth-doc-002-chunk-01",
        doc_id="synth-doc-002",
        title="Note synthetique sans pagination",
        solution="solution-beta",
        content="Passage issu d'un format texte sans numero de page.",
    )

    assert passage.page is None


@pytest.mark.parametrize(
    "field_name,bad_value",
    [
        ("chunk_id", ""),
        ("chunk_id", "   "),
        ("doc_id", ""),
        ("doc_id", "  \t "),
        ("title", ""),
        ("title", "   "),
        ("solution", ""),
        ("solution", "   "),
        ("content", ""),
        ("content", "   \n  "),
        ("page", 0),
        ("page", -3),
        ("page", True),
    ],
)
def test_passage_rejects_invalid_fields(field_name: str, bad_value: object) -> None:
    payload: dict[str, object] = {
        "chunk_id": "synth-doc-001-chunk-01",
        "doc_id": "synth-doc-001",
        "title": "Document synthetique",
        "solution": "solution-alpha",
        "content": "Texte synthetique valide.",
        "page": 2,
    }
    payload[field_name] = bad_value

    with pytest.raises(ValidationError):
        Passage(**payload)


def test_retrieval_result_extends_passage_with_score() -> None:
    result = RetrievalResult(
        chunk_id="synth-doc-003-chunk-02",
        doc_id="synth-doc-003",
        title="Manuel synthetique",
        solution="solution-gamma",
        content="Extrait synthetique retrouve par le moteur.",
        page=4,
        score=0.87,
    )

    assert isinstance(result, Passage)
    assert result.score == 0.87


@pytest.mark.parametrize("bad_score", [math.nan, math.inf, -math.inf, True])
def test_retrieval_result_rejects_non_finite_score(bad_score: float | bool) -> None:
    with pytest.raises(ValidationError):
        RetrievalResult(
            chunk_id="synth-doc-003-chunk-02",
            doc_id="synth-doc-003",
            title="Manuel synthetique",
            solution="solution-gamma",
            content="Extrait synthetique retrouve par le moteur.",
            score=bad_score,
        )


def test_source_supports_minimal_and_full_citation_contracts() -> None:
    minimal = Source(doc_id="synth-doc-004", title="Guide synthetique")
    assert minimal.doc_id == "synth-doc-004"
    assert minimal.title == "Guide synthetique"
    assert minimal.chunk_id is None
    assert minimal.solution is None
    assert minimal.content is None
    assert minimal.page is None
    assert minimal.score is None

    detailed = Source(
        doc_id="synth-doc-004",
        title="Guide synthetique",
        chunk_id="synth-doc-004-chunk-01",
        solution="solution-delta",
        content="Passage synthetique cite dans la reponse.",
        page=3,
        score=0.92,
    )
    assert detailed.chunk_id == "synth-doc-004-chunk-01"
    assert detailed.solution == "solution-delta"
    assert detailed.content == "Passage synthetique cite dans la reponse."
    assert detailed.page == 3
    assert detailed.score == 0.92


@pytest.mark.parametrize(
    "field_name,bad_value",
    [
        ("doc_id", ""),
        ("title", "  "),
        ("chunk_id", "   "),
        ("solution", ""),
        ("content", " \n "),
        ("page", 0),
        ("page", False),
        ("score", math.nan),
        ("score", True),
    ],
)
def test_source_rejects_invalid_optional_and_required_fields(
    field_name: str, bad_value: object
) -> None:
    payload: dict[str, object] = {
        "doc_id": "synth-doc-004",
        "title": "Guide synthetique",
        "chunk_id": "synth-doc-004-chunk-01",
        "solution": "solution-delta",
        "content": "Texte synthetique valide.",
        "page": 1,
        "score": 0.5,
    }
    payload[field_name] = bad_value

    with pytest.raises(ValidationError):
        Source(**payload)


def test_ask_request_and_response_contracts_preserve_compatibility() -> None:
    request = AskRequest(question="  Question synthetique de test ?  ")
    assert request.question == "Question synthetique de test ?"
    assert request.scope == "ecosystem"

    with pytest.raises(ValidationError):
        AskRequest(question="   ")

    response = AskResponse(
        answer="Reponse synthetique fondee sur une source.",
        answerable=True,
        sources=[Source(doc_id="synth-doc-001", title="Document synthetique", page=2)],
        retriever="bm25",
        generator="extractive",
        trace_id="trace-synth-001",
    )
    assert len(response.sources) == 1
    assert response.sources[0].page == 2
