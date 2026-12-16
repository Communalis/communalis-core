import pytest
from pydantic import ValidationError

from backend.app.ingestion.chunking import (
    ChunkingConfig,
    chunk_pages,
    chunk_text,
    normalize_text,
    split_text,
)
from backend.app.schemas.contracts import Passage


@pytest.mark.parametrize(
    "chunk_size,chunk_overlap",
    [
        (0, 0),
        (-10, 0),
        (100, -1),
        (100, 100),
        (100, 150),
        (True, 0),
        (100, False),
        (2.5, 0),
        (100, 1.5),
        (100.0, 0),
        ("100", 0),
    ],
)
def test_chunking_config_rejects_invalid_rules(
    chunk_size: object, chunk_overlap: object
) -> None:
    with pytest.raises(ValueError):
        ChunkingConfig(chunk_size=chunk_size, chunk_overlap=chunk_overlap)  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        split_text("Texte synthetique valide.", chunk_size=chunk_size, chunk_overlap=chunk_overlap)  # type: ignore[arg-type]


def test_normalize_text_cleans_whitespace_and_newlines() -> None:
    raw = "  Ligne   un\tavec  espaces.\r\n\r\n\r\n  Ligne   deux.  \r"
    assert normalize_text(raw) == "Ligne un avec espaces.\n\nLigne deux."


@pytest.mark.parametrize("empty_input", ["", "   ", "\n\t\r\n  "])
def test_chunk_text_returns_empty_list_for_blank_text(empty_input: str) -> None:
    passages = chunk_text(
        empty_input,
        doc_id="synth-doc-001",
        title="Document synthetique vide",
        solution="solution-alpha",
        page=1,
    )

    assert passages == []


def test_chunk_text_handles_short_text_as_single_passage() -> None:
    passages = chunk_text(
        "Ceci est un court paragraphe synthetique de demonstration.",
        doc_id="synth-doc-002",
        title="Guide synthetique court",
        solution="solution-beta",
        page=2,
        chunk_size=200,
        chunk_overlap=40,
    )

    assert len(passages) == 1
    passage = passages[0]
    assert isinstance(passage, Passage)
    assert passage.chunk_id == "synth-doc-002-chunk-01"
    assert passage.doc_id == "synth-doc-002"
    assert passage.title == "Guide synthetique court"
    assert passage.solution == "solution-beta"
    assert passage.page == 2
    assert passage.content == "Ceci est un court paragraphe synthetique de demonstration."


def test_chunk_text_splits_long_text_with_overlap_and_metadata() -> None:
    sentences = [
        f"Phrase synthetique numero {idx:02d} pour verifier le decoupage et le chevauchement."
        for idx in range(1, 13)
    ]
    long_text = " ".join(sentences)

    passages = chunk_text(
        long_text,
        doc_id="synth-doc-003",
        title="Manuel synthetique long",
        solution="solution-gamma",
        page=5,
        chunk_size=180,
        chunk_overlap=45,
    )

    assert len(passages) >= 4
    assert [p.chunk_id for p in passages] == [
        f"synth-doc-003-chunk-{idx:02d}" for idx in range(1, len(passages) + 1)
    ]

    for passage in passages:
        assert len(passage.content) <= 180
        assert passage.doc_id == "synth-doc-003"
        assert passage.title == "Manuel synthetique long"
        assert passage.solution == "solution-gamma"
        assert passage.page == 5

    # Verifier la presence d'un chevauchement entre passages consecutifs.
    for prev, curr in zip(passages, passages[1:]):
        prev_tail_words = prev.content.split()[-3:]
        assert any(word in curr.content for word in prev_tail_words)


def test_split_text_handles_unbroken_token_and_zero_overlap() -> None:
    token = "x" * 75
    pieces = split_text(token, chunk_size=30, chunk_overlap=5)
    assert pieces == ["x" * 30, "x" * 30, "x" * 25]

    zero_overlap = split_text("alpha beta gamma delta", chunk_size=10, chunk_overlap=0)
    assert zero_overlap == ["alpha beta", "gamma", "delta"]


def test_chunk_pages_preserves_page_numbers_and_unique_chunk_ids() -> None:
    pages = [
        (1, "Premier paragraphe synthetique sur la page un. " * 4),
        (2, "   "),
        (3, "Contenu synthetique de la troisieme page. " * 4),
    ]

    passages = chunk_pages(
        pages,
        doc_id="synth-doc-004",
        title="Rapport synthetique multipage",
        solution="solution-delta",
        chunk_size=90,
        chunk_overlap=20,
    )

    assert len(passages) >= 4
    chunk_ids = [p.chunk_id for p in passages]
    assert len(chunk_ids) == len(set(chunk_ids))
    assert chunk_ids == [
        f"synth-doc-004-chunk-{idx:02d}" for idx in range(1, len(passages) + 1)
    ]
    assert {p.page for p in passages} == {1, 3}
    assert all(p.doc_id == "synth-doc-004" for p in passages)
    assert all(p.title == "Rapport synthetique multipage" for p in passages)
    assert all(p.solution == "solution-delta" for p in passages)


@pytest.mark.parametrize("bad_start_index", [0, -1, 1.5, True, "1"])
def test_chunk_text_rejects_invalid_start_index(bad_start_index: object) -> None:
    with pytest.raises(ValueError):
        chunk_text(
            "Texte valide",
            doc_id="synth-doc-005",
            title="Titre synthetique",
            solution="solution-alpha",
            start_index=bad_start_index,  # type: ignore[arg-type]
        )


def test_chunk_text_rejects_invalid_metadata_even_when_text_is_empty() -> None:
    with pytest.raises(ValidationError):
        chunk_text(
            "",
            doc_id="",
            title="Titre synthetique",
            solution="solution-alpha",
        )
