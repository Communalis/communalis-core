import json
from pathlib import Path

import pytest

from backend.app.evaluation import (
    EvalCase,
    EvaluationError,
    EvaluationFileNotFoundError,
    evaluate_cases,
    evaluate_from_files,
    load_eval_cases,
)
from backend.app.retrieval.bm25 import BM25Retriever
from backend.app.retrieval.index_store import save_index
from backend.app.schemas.contracts import Passage, RetrievalResult


def _synthetic_passages() -> list[Passage]:
    return [
        Passage(
            chunk_id="synth-alpha-01-chunk-01",
            doc_id="synth-alpha-01",
            title="Protocole acces alpha",
            solution="solution-alpha",
            content="Procedure synthetique de badge magnetique pour acceder au local alpha.",
            page=1,
        ),
        Passage(
            chunk_id="synth-alpha-02-chunk-01",
            doc_id="synth-alpha-02",
            title="Maintenance vanne alpha",
            solution="solution-alpha",
            content="Controle periodique du capteur hydraulique et inspection de la soupape.",
            page=3,
        ),
        Passage(
            chunk_id="synth-beta-01-chunk-01",
            doc_id="synth-beta-01",
            title="Guide securite beta",
            solution="solution-beta",
            content="Consigne synthetique de badge securite et port obligatoire des gants.",
            page=2,
        ),
        Passage(
            chunk_id="synth-gamma-01-chunk-01",
            doc_id="synth-gamma-01",
            title="Notice atelier gamma",
            solution="solution-gamma",
            content="Enregistrement manuel des prets d'outils et verification hebdomadaire.",
            page=None,
        ),
    ]


def _synthetic_eval_cases() -> list[EvalCase]:
    return [
        EvalCase(
            case_id="q-alpha-badge",
            question="Comment acceder avec le badge magnetique alpha ?",
            expected_doc_ids=["synth-alpha-01"],
            expected_behavior="answer",
            scope="ecosystem",
            solutions=None,
        ),
        EvalCase(
            case_id="q-filter-beta-badge",
            question="Consigne de badge securite",
            expected_doc_ids=["synth-beta-01"],
            expected_behavior="answer",
            scope="solution",
            solutions=["solution-beta"],
        ),
        EvalCase(
            case_id="q-refuse-out-of-corpus",
            question="solde financier individuel inexistant_xyz",
            expected_doc_ids=[],
            expected_behavior="refuse",
            scope="ecosystem",
            solutions=None,
        ),
        EvalCase(
            case_id="q-refuse-filtered-out",
            question="capteur hydraulique soupape",
            expected_doc_ids=[],
            expected_behavior="refuse",
            scope="solution",
            solutions=["solution-gamma"],
        ),
    ]


class _LeakyRetriever:
    """Faux retriever volontairement defaillant pour tester la detection de fuite."""

    name = "leaky"

    def search(
        self,
        query: str,
        *,
        scope: str,
        solutions: list[str] | None,
        k: int,
    ) -> list[RetrievalResult]:
        del query, scope, solutions, k
        return [
            RetrievalResult(
                chunk_id="synth-beta-01-chunk-01",
                doc_id="synth-beta-01",
                title="Guide securite beta",
                solution="solution-beta",
                content="Contenu appartenant a solution-beta retourne malgre le filtre.",
                page=2,
                score=0.9,
            )
        ]


def test_evaluate_cases_is_reproducible_and_measures_relevance_filters_and_refusals() -> None:
    retriever = BM25Retriever(_synthetic_passages())
    cases = _synthetic_eval_cases()

    report_a = evaluate_cases(cases, retriever=retriever, k=4)
    report_b = evaluate_cases(cases, retriever=retriever, k=4)

    assert report_a.model_dump() == report_b.model_dump()
    assert report_a.total_cases == 4
    assert report_a.answer_cases == 2
    assert report_a.refuse_cases == 2
    assert report_a.mean_recall_at_k == pytest.approx(1.0)
    assert report_a.mean_precision_at_k is not None
    assert 0.0 < report_a.mean_precision_at_k <= 1.0
    assert report_a.answer_behavior_rate == pytest.approx(1.0)
    assert report_a.refusal_rate == pytest.approx(1.0)
    assert report_a.filter_compliance_rate == pytest.approx(1.0)
    assert report_a.citation_consistency_rate == pytest.approx(1.0)
    assert report_a.filter_leaks == 0

    by_id = {item.case_id: item for item in report_a.results}
    assert by_id["q-filter-beta-badge"].retrieved_solutions == ["solution-beta"]
    assert by_id["q-filter-beta-badge"].cited_doc_ids == ["synth-beta-01"]
    assert by_id["q-refuse-out-of-corpus"].answerable is False
    assert by_id["q-refuse-filtered-out"].answerable is False
    assert by_id["q-refuse-filtered-out"].filter_respected is True


def test_evaluate_cases_detects_filter_leak_and_unexpected_answer_on_refusal() -> None:
    leaky_cases = [
        EvalCase(
            case_id="q-leak-solution",
            question="Consigne badge",
            expected_doc_ids=["synth-alpha-01"],
            expected_behavior="answer",
            scope="solution",
            solutions=["solution-alpha"],
        ),
        EvalCase(
            case_id="q-false-answer",
            question="Question hors corpus",
            expected_doc_ids=[],
            expected_behavior="refuse",
            scope="solution",
            solutions=[],
        ),
    ]

    report = evaluate_cases(leaky_cases, retriever=_LeakyRetriever(), k=4)

    assert report.filter_leaks == 2
    assert report.filter_compliance_rate == pytest.approx(0.0)
    assert report.mean_recall_at_k == pytest.approx(0.0)
    assert report.refusal_rate == pytest.approx(0.0)
    assert report.results[0].filter_respected is False
    assert report.results[1].behavior_matched is False


def test_evaluate_cases_handles_partial_recall_with_small_k() -> None:
    retriever = BM25Retriever(_synthetic_passages())
    cases = [
        EvalCase(
            case_id="q-multi-expected",
            question="badge magnetique",
            expected_doc_ids=["synth-alpha-01", "synth-beta-01"],
            expected_behavior="answer",
        )
    ]

    report_k1 = evaluate_cases(cases, retriever=retriever, k=1)
    report_k3 = evaluate_cases(cases, retriever=retriever, k=3)

    assert report_k1.mean_recall_at_k == pytest.approx(0.5)
    assert report_k3.mean_recall_at_k == pytest.approx(1.0)
    assert report_k1.citation_consistency_rate == pytest.approx(1.0)


def test_evaluate_from_files_loads_jsonl_and_index(tmp_path: Path) -> None:
    index_path = tmp_path / "index.json"
    questions_path = tmp_path / "questions.jsonl"

    save_index(_synthetic_passages(), index_path)
    lines = [
        json.dumps(case.model_dump(), ensure_ascii=False)
        for case in _synthetic_eval_cases()
    ]
    questions_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    report = evaluate_from_files(questions_path, index_path, k=4)
    assert report.total_cases == 4
    assert report.mean_recall_at_k == pytest.approx(1.0)
    assert report.refusal_rate == pytest.approx(1.0)
    assert report.filter_leaks == 0


def test_load_eval_cases_and_evaluate_cases_raise_explicit_errors(
    tmp_path: Path,
) -> None:
    with pytest.raises(EvaluationFileNotFoundError, match="introuvable"):
        load_eval_cases(tmp_path / "missing.jsonl")

    bad_json = tmp_path / "bad.jsonl"
    bad_json.write_text("{broken\n", encoding="utf-8")
    with pytest.raises(EvaluationError, match="JSON invalide"):
        load_eval_cases(bad_json)

    inconsistent = tmp_path / "inconsistent.jsonl"
    inconsistent.write_text(
        json.dumps(
            {
                "question": "Question invalide",
                "expected_doc_ids": ["doc-1"],
                "expected_behavior": "refuse",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(EvaluationError, match="cas invalide"):
        load_eval_cases(inconsistent)

    empty_file = tmp_path / "empty.jsonl"
    empty_file.write_text("\n  \n", encoding="utf-8")
    with pytest.raises(EvaluationError, match="Aucun cas"):
        load_eval_cases(empty_file)

    retriever = BM25Retriever(_synthetic_passages())
    with pytest.raises(EvaluationError, match="vide"):
        evaluate_cases([], retriever=retriever)
    with pytest.raises(EvaluationError, match="entier >= 1"):
        evaluate_cases(_synthetic_eval_cases(), retriever=retriever, k=0)
