from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, BeforeValidator, Field


def _validate_non_empty_stripped(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("La valeur ne peut pas etre vide")
    return cleaned


def _validate_non_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("Le texte ne peut pas etre vide")
    return value


def _reject_bool(value: object) -> object:
    if isinstance(value, bool):
        raise ValueError("Un booleen n'est pas accepte pour ce champ numerique")
    return value


NonEmptyStr = Annotated[str, AfterValidator(_validate_non_empty_stripped)]
NonBlankStr = Annotated[str, AfterValidator(_validate_non_blank)]
PageNumber = Annotated[int, BeforeValidator(_reject_bool), Field(ge=1)]
FiniteScore = Annotated[float, BeforeValidator(_reject_bool), Field(allow_inf_nan=False)]


class AskRequest(BaseModel):
    """Requete adressee au endpoint conversationnel."""

    question: NonEmptyStr = Field(min_length=1, max_length=4000)
    scope: Literal["ecosystem", "solution"] = "ecosystem"
    language: str = "fr"
    conversation_id: UUID | None = None
    solutions: list[str] | None = None


class Passage(BaseModel):
    """Contrat d'un passage documentaire indexable."""

    chunk_id: NonEmptyStr
    doc_id: NonEmptyStr
    title: NonEmptyStr
    solution: NonEmptyStr
    content: NonBlankStr
    page: PageNumber | None = None


class RetrievalResult(Passage):
    """Passage retourne par un moteur de recherche avec son score."""

    score: FiniteScore


class Source(BaseModel):
    """Reference verifiable d'un document ou d'un passage cite."""

    doc_id: NonEmptyStr
    title: NonEmptyStr
    chunk_id: NonEmptyStr | None = None
    solution: NonEmptyStr | None = None
    content: NonBlankStr | None = None
    page: PageNumber | None = None
    score: FiniteScore | None = None


class AskResponse(BaseModel):
    """Reponse structuree retournee par l'API."""

    answer: str
    answerable: bool
    sources: list[Source] = Field(default_factory=list)
    retriever: str
    generator: str
    trace_id: str
    conversation_id: UUID | None = None


class ConversationMessageResponse(BaseModel):
    id: UUID
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime


class ConversationResponse(BaseModel):
    id: UUID
    created_at: datetime
    updated_at: datetime
    messages: list[ConversationMessageResponse] = Field(default_factory=list)
