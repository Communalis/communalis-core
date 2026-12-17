"""Execution et calcul des metriques d'evaluation technique."""

from __future__ import annotations

from collections.abc import Sequence
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

from backend.app.generation.base import Generator
from backend.app.generation.extractive import ExtractiveGenerator
from backend.app.orchestration.pipeline import Orchestrator
from backend.app.retrieval.base import Retriever
from backend.app.retrieval.bm25 import BM25Retriever
from backend.app.schemas.contracts import AskRequest, NonEmptyStr, RetrievalResult


class EvaluationError(ValueError):
    """Erreur explicite lors du chargement ou de l'execution d'une evaluation."""


class EvaluationFileNotFoundError(EvaluationError, FileNotFoundError):
    """Fichier de jeu d'evaluation introuvable."""


class EvalCase(BaseModel):
    """Cas de test d'evaluation (question, sources et comportement attendus)."""

    case_id: str | None = None
    question: NonEmptyStr
    expected_doc_ids: list[NonEmptyStr] = Field(default_factory=list)
    expected_behavior: Literal["answer", "refuse"]
    scope: Literal["ecosystem", "solution"] = "ecosystem"
    solutions: list[str] | None = None

    @model_validator(mode="after")
    def _validate_behavior_consistency(self) -> EvalCase:
        if self.expected_behavior == "refuse" and self.expected_doc_ids:
            raise ValueError(
                "Un cas avec expected_behavior='refuse' ne doit pas definir expected_doc_ids"
            )
        if self.expected_behavior == "answer" and not self.expected_doc_ids:
            raise ValueError(
                "Un cas avec expected_behavior='answer' doit specifier au moins un doc_id attendu"
            )
        return self


class EvalCaseResult(BaseModel):
    """Resultat technique detaille pour une question d'evaluation."""

    case_id: str | None = None
    question: str
    expected_behavior: Literal["answer", "refuse"]
    expected_doc_ids: list[str]
    scope: Literal["ecosystem", "solution"]
    solutions: list[str] | None = None
    retrieved_doc_ids: list[str]
    retrieved_solutions: list[str]
    cited_doc_ids: list[str]
    answerable: bool
    recall_at_k: float | None = None
    precision_at_k: float | None = None
    hit_at_k: bool | None = None
    behavior_matched: bool
    filter_respected: bool
    citations_consistent: bool


class EvaluationReport(BaseModel):
    """Rapport agrege sans seuils metier figes."""

    k: int = Field(ge=1)
    total_cases: int = Field(ge=0)
    answer_cases: int = Field(ge=0)
    refuse_cases: int = Field(ge=0)
    mean_recall_at_k: float | None = None
    mean_precision_at_k: float | None = None
    answer_behavior_rate: float | None = None
    refusal_rate: float | None = None
    filter_compliance_rate: float
    citation_consistency_rate: float
    filter_leaks: int = Field(ge=0)
    results: list[EvalCaseResult] = Field(default_factory=list)


def load_eval_cases(questions_path: Path | str) -> list[EvalCase]:
    """Charge et valide un jeu de questions d'evaluation au format JSONL."""
    path = Path(questions_path)
    if not path.exists():
        raise EvaluationFileNotFoundError(f"Fichier d'evaluation introuvable: {path}")
    if not path.is_file():
        raise EvaluationError(f"Le chemin d'evaluation n'est pas un fichier: {path}")

    try:
        raw_text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise EvaluationError(f"Lecture impossible pour {path}: {exc}") from exc

    cases: list[EvalCase] = []
    for line_number, line in enumerate(raw_text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise EvaluationError(f"{path}:{line_number}: JSON invalide ({exc})") from exc
        if not isinstance(payload, dict):
            raise EvaluationError(
                f"{path}:{line_number}: chaque ligne doit etre un objet JSON"
            )
        try:
            cases.append(EvalCase.model_validate(payload))
        except ValidationError as exc:
            raise EvaluationError(f"{path}:{line_number}: cas invalide ({exc})") from exc

    if not cases:
        raise EvaluationError(f"Aucun cas d'evaluation trouve dans {path}")
    return cases


def _check_filter_compliance(
    case: EvalCase, results: Sequence[RetrievalResult]
) -> bool:
    """Verifie qu'aucun resultat hors perimetre ou hors solution autorisee ne fuit."""
    if case.solutions is None:
        if case.scope == "solution":
            return len(results) == 0
        return True

    allowed = {item.strip().casefold() for item in case.solutions if item.strip()}
    if not allowed:
        return len(results) == 0
    return all(item.solution.strip().casefold() in allowed for item in results)


def _mean(values: Sequence[float]) -> float | None:
    if not values:
        return None
    return sum(values) / len(values)


def evaluate_cases(
    cases: Sequence[EvalCase | dict],
    *,
    retriever: Retriever,
    generator: Generator | None = None,
    k: int = 4,
) -> EvaluationReport:
    """Execute une evaluation technique deterministe sur des cas donnes."""
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise EvaluationError("k doit etre un entier >= 1")

    validated_cases: list[EvalCase] = []
    for idx, item in enumerate(cases, start=1):
        try:
            validated_cases.append(
                item if isinstance(item, EvalCase) else EvalCase.model_validate(item)
            )
        except ValidationError as exc:
            raise EvaluationError(f"Cas d'evaluation #{idx} invalide: {exc}") from exc

    if not validated_cases:
        raise EvaluationError("La liste des cas d'evaluation ne peut pas etre vide")

    orchestrator = Orchestrator(
        retriever=retriever,
        generator=generator or ExtractiveGenerator(),
    )

    case_results: list[EvalCaseResult] = []
    recalls: list[float] = []
    precisions: list[float] = []
    answer_matches: list[float] = []
    refusal_matches: list[float] = []

    for case in validated_cases:
        retrieved = retriever.search(
            case.question,
            scope=case.scope,
            solutions=case.solutions,
            k=k,
        )
        orchestrator_results = (
            retrieved
            if k >= 4
            else retriever.search(
                case.question,
                scope=case.scope,
                solutions=case.solutions,
                k=4,
            )
        )
        response = orchestrator.run(
            AskRequest(
                question=case.question,
                scope=case.scope,
                solutions=case.solutions,
            )
        )

        retrieved_doc_ids = list(dict.fromkeys(item.doc_id for item in retrieved))
        retrieved_solutions = list(dict.fromkeys(item.solution for item in retrieved))
        orchestrator_doc_ids = {item.doc_id for item in orchestrator_results}
        cited_doc_ids = [source.doc_id for source in response.sources]

        filter_respected = _check_filter_compliance(
            case, retrieved
        ) and _check_filter_compliance(case, orchestrator_results)
        if response.answerable:
            citations_consistent = bool(cited_doc_ids) and set(cited_doc_ids).issubset(
                orchestrator_doc_ids
            )
        else:
            citations_consistent = len(cited_doc_ids) == 0

        if case.expected_behavior == "answer":
            expected_set = set(case.expected_doc_ids)
            matched_docs = set(retrieved_doc_ids) & expected_set
            recall = len(matched_docs) / len(expected_set)
            precision = (
                sum(1 for item in retrieved if item.doc_id in expected_set) / len(retrieved)
                if retrieved
                else 0.0
            )
            hit = bool(matched_docs)
            behavior_matched = response.answerable is True
            recalls.append(recall)
            precisions.append(precision)
            answer_matches.append(1.0 if behavior_matched else 0.0)
        else:
            recall = None
            precision = None
            hit = None
            behavior_matched = (response.answerable is False) and (len(cited_doc_ids) == 0)
            refusal_matches.append(1.0 if behavior_matched else 0.0)

        case_results.append(
            EvalCaseResult(
                case_id=case.case_id,
                question=case.question,
                expected_behavior=case.expected_behavior,
                expected_doc_ids=list(case.expected_doc_ids),
                scope=case.scope,
                solutions=list(case.solutions) if case.solutions is not None else None,
                retrieved_doc_ids=retrieved_doc_ids,
                retrieved_solutions=retrieved_solutions,
                cited_doc_ids=cited_doc_ids,
                answerable=response.answerable,
                recall_at_k=recall,
                precision_at_k=precision,
                hit_at_k=hit,
                behavior_matched=behavior_matched,
                filter_respected=filter_respected,
                citations_consistent=citations_consistent,
            )
        )

    total = len(case_results)
    filter_leaks = sum(1 for item in case_results if not item.filter_respected)
    consistent_citations = sum(1 for item in case_results if item.citations_consistent)

    return EvaluationReport(
        k=k,
        total_cases=total,
        answer_cases=len(answer_matches),
        refuse_cases=len(refusal_matches),
        mean_recall_at_k=_mean(recalls),
        mean_precision_at_k=_mean(precisions),
        answer_behavior_rate=_mean(answer_matches),
        refusal_rate=_mean(refusal_matches),
        filter_compliance_rate=(total - filter_leaks) / total,
        citation_consistency_rate=consistent_citations / total,
        filter_leaks=filter_leaks,
        results=case_results,
    )


def evaluate_from_files(
    questions_path: Path | str,
    index_path: Path | str,
    *,
    k: int = 4,
) -> EvaluationReport:
    """Charge un jeu JSONL et un index local puis execute l'evaluation."""
    cases = load_eval_cases(questions_path)
    retriever = BM25Retriever.from_index_file(index_path)
    return evaluate_cases(cases, retriever=retriever, k=k)
