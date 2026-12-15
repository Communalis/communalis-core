from typing import Literal

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    scope: Literal["ecosystem", "solution"] = "ecosystem"
    language: str = "fr"
    conversation_id: str | None = None
    solutions: list[str] | None = None


class Source(BaseModel):
    doc_id: str
    title: str
    page: int | None = None


class RetrievalResult(BaseModel):
    chunk_id: str
    doc_id: str
    solution: str
    content: str
    page: int | None = None
    score: float


class AskResponse(BaseModel):
    answer: str
    answerable: bool
    sources: list[Source] = Field(default_factory=list)
    retriever: str
    generator: str
    trace_id: str
