from pydantic import BaseModel, Field


class DocumentManifestEntry(BaseModel):
    doc_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    solution: str = Field(min_length=1)
    source: str = Field(min_length=1)
    license: str = Field(min_length=1)
    consent: bool
    sensitivity: str = Field(min_length=1)
    path: str = Field(min_length=1)
    sha256: str = Field(min_length=64, max_length=64)
