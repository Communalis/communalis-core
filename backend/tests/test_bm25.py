from pathlib import Path

import pytest

from backend.app.retrieval.bm25 import BM25Retriever, tokenize
from backend.app.retrieval.index_store import save_index
from backend.app.schemas.contracts import Passage, RetrievalResult


def _synthetic_corpus() -> list[Passage]:
    return [
        Passage(
            chunk_id="synth-alpha-01-chunk-01",
            doc_id="synth-alpha-01",
            title="Protocole de maintenance alpha",
            solution="solution-alpha",
            content="Verification de la vanne hydraulique et controle de pression avant mise en route.",
            page=1,
        ),
        Passage(
            chunk_id="synth-alpha-02-chunk-01",
            doc_id="synth-alpha-02",
            title="Journal synthetique alpha",
            solution="solution-alpha",
            content="Controle quotidien des capteurs de temperature sur le site pilote.",
            page=2,
        ),
        Passage(
            chunk_id="synth-beta-01-chunk-01",
            doc_id="synth-beta-01",
            title="Guide securite beta",
            solution="solution-beta",
            content="Procedure de securite : port du casque obligatoire et controle de pression vanne.",
            page=4,
        ),
        Passage(
            chunk_id="synth-gamma-01-chunk-01",
            doc_id="synth-gamma-01",
            title="Manuel acces gamma",
            solution="solution-gamma",
            content="Badge d'acces requis pour l'atelier et registre de pret des equipements.",
            page=None,
        ),
    ]


def test_tokenize_folds_accents_and_case() -> None:
    assert tokenize("Sécurité de l'accès : Équipement V1 !") == [
        "securite",
        "de",
        "l",
        "acces",
        "equipement",
        "v1",
    ]


def test_bm25_ranks_most_relevant_passage_first_and_deterministically() -> None:
    corpus = _synthetic_corpus()
    retriever_a = BM25Retriever(corpus)
    retriever_b = BM25Retriever(list(reversed(corpus)))

    results_a = retriever_a.search(
        "vanne hydraulique pression",
        scope="ecosystem",
        solutions=None,
        k=4,
    )
    results_b = retriever_b.search(
        "vanne hydraulique pression",
        scope="ecosystem",
        solutions=None,
        k=4,
    )

    assert len(results_a) == 2
    assert all(isinstance(item, RetrievalResult) for item in results_a)
    assert results_a[0].chunk_id == "synth-alpha-01-chunk-01"
    assert results_a[1].chunk_id == "synth-beta-01-chunk-01"
    assert results_a[0].score > results_a[1].score > 0.0
    assert [r.chunk_id for r in results_a] == [r.chunk_id for r in results_b]
    assert [r.score for r in results_a] == pytest.approx([r.score for r in results_b])


def test_bm25_respects_k_limit_and_accent_folding() -> None:
    retriever = BM25Retriever(_synthetic_corpus())

    top_one = retriever.search("securite equipement acces", scope="ecosystem", solutions=None, k=1)
    assert len(top_one) == 1
    assert top_one[0].chunk_id in {"synth-beta-01-chunk-01", "synth-gamma-01-chunk-01"}

    top_zero = retriever.search("vanne", scope="ecosystem", solutions=None, k=0)
    assert top_zero == []


def test_bm25_filters_by_scope_and_solutions_without_leaking() -> None:
    # Le document beta contient deux occurrences de "securite" (titre + contenu),
    # alors qu'alpha n'en contient pas.
    corpus = _synthetic_corpus() + [
        Passage(
            chunk_id="synth-alpha-03-chunk-01",
            doc_id="synth-alpha-03",
            title="Regles generales alpha",
            solution="solution-alpha",
            content="Rappel de securite pour les operateurs du module alpha.",
            page=3,
        ),
    ]
    retriever = BM25Retriever(corpus)

    # Sans filtre : beta arrive devant alpha.
    unfiltered = retriever.search("securite", scope="ecosystem", solutions=None, k=5)
    assert [r.solution for r in unfiltered] == ["solution-beta", "solution-alpha"]

    # Avec scope="solution" sur solution-alpha : beta ne doit jamais fuiter.
    alpha_only = retriever.search(
        "securite",
        scope="solution",
        solutions=["solution-alpha"],
        k=5,
    )
    assert len(alpha_only) == 1
    assert alpha_only[0].solution == "solution-alpha"
    assert alpha_only[0].chunk_id == "synth-alpha-03-chunk-01"

    # Filtre multi-solutions (insensible a la casse et aux espaces).
    multi = retriever.search(
        "securite acces",
        scope="solution",
        solutions=[" Solution-Alpha ", "solution-gamma"],
        k=5,
    )
    assert multi
    assert {r.solution for r in multi}.issubset({"solution-alpha", "solution-gamma"})
    assert all(r.solution != "solution-beta" for r in multi)

    # Filtre solutions explicite en scope="ecosystem" : aucune fuite hors liste.
    eco_filtered = retriever.search(
        "vanne pression",
        scope="ecosystem",
        solutions=["solution-beta"],
        k=5,
    )
    assert [r.solution for r in eco_filtered] == ["solution-beta"]

    # scope="solution" sans solution autorisee : fail-closed (aucun resultat).
    assert retriever.search("securite", scope="solution", solutions=None, k=5) == []
    assert retriever.search("securite", scope="solution", solutions=[], k=5) == []
    assert retriever.search("securite", scope="solution", solutions=["   "], k=5) == []


def test_bm25_returns_empty_results_for_empty_corpus_or_unmatched_query() -> None:
    empty_retriever = BM25Retriever()
    assert empty_retriever.search("vanne", scope="ecosystem", solutions=None, k=4) == []

    retriever = BM25Retriever(_synthetic_corpus())
    assert retriever.search("", scope="ecosystem", solutions=None, k=4) == []
    assert retriever.search("   ???   ", scope="ecosystem", solutions=None, k=4) == []
    assert retriever.search("terme_inexistant_xyz", scope="ecosystem", solutions=None, k=4) == []


def test_bm25_loads_from_local_index_file(tmp_path: Path) -> None:
    index_path = tmp_path / "index.json"
    save_index(_synthetic_corpus(), index_path)

    retriever = BM25Retriever.from_index_file(index_path)
    results = retriever.search(
        "badge atelier equipements",
        scope="solution",
        solutions=["solution-gamma"],
        k=3,
    )

    assert len(results) == 1
    result = results[0]
    assert result.chunk_id == "synth-gamma-01-chunk-01"
    assert result.doc_id == "synth-gamma-01"
    assert result.title == "Manuel acces gamma"
    assert result.solution == "solution-gamma"
    assert result.page is None
    assert result.score > 0.0


def test_bm25_rejects_invalid_parameters_and_duplicates() -> None:
    with pytest.raises(ValueError, match="k1"):
        BM25Retriever(k1=0)
    with pytest.raises(ValueError, match="b"):
        BM25Retriever(b=1.5)
    with pytest.raises(ValueError, match="b"):
        BM25Retriever(b=True)

    duplicate = _synthetic_corpus()[0]
    with pytest.raises(ValueError, match="chunk_id duplique"):
        BM25Retriever([duplicate, duplicate])

    retriever = BM25Retriever(_synthetic_corpus())
    with pytest.raises(ValueError, match="Perimetre"):
        retriever.search("vanne", scope="invalide", solutions=None, k=4)
    with pytest.raises(ValueError, match="k doit etre"):
        retriever.search("vanne", scope="ecosystem", solutions=None, k=-1)
    with pytest.raises(ValueError, match="k doit etre"):
        retriever.search("vanne", scope="ecosystem", solutions=None, k=True)
