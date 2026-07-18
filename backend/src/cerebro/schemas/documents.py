"""Wire models for the document corpus (upload + async ingestion)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class IngestionStatus(StrEnum):
    """Lifecycle of a document through the ingestion pipeline."""

    PENDING = "pending"
    EXTRACTING = "extracting"
    CHUNKING = "chunking"
    EMBEDDING = "embedding"
    READY = "ready"
    FAILED = "failed"


class DocumentModel(BaseModel):
    """A single uploaded document and its ingestion state."""

    id: str
    filename: str
    mime_type: str
    size_bytes: int
    status: IngestionStatus
    error: str | None = None
    page_count: int | None = None
    chunk_count: int | None = None
    created_at: datetime
    updated_at: datetime


class DocumentListResponse(BaseModel):
    documents: list[DocumentModel] = Field(default_factory=list)


class UploadResponse(BaseModel):
    """Result of an upload request: the documents accepted for ingestion."""

    documents: list[DocumentModel] = Field(default_factory=list)
