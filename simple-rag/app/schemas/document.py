"""Pydantic models for documents and chunks.

These models are shared between the services (which produce them) and the API
layer (which serializes them). Keeping them in one place means the contract is
defined once.
"""

from __future__ import annotations

from typing import Any, Dict

from pydantic import BaseModel, Field


class Document(BaseModel):
    """A parsed document, ready to be chunked."""

    id: str  # stable slug derived from the filename, e.g. "student_guide"
    source_filename: str  # original file name, preserved for provenance
    content: str  # extracted, stripped text
    file_type: str  # txt | md | pdf | docx
    char_count: int = 0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DocumentChunk(BaseModel):
    """One piece of a document, ready to be embedded and stored."""

    id: str  # stable identifier: f"{document_id}_{chunk_index:03d}"
    document_id: str
    source_filename: str
    chunk_index: int
    content: str
    start_offset: int = 0
    end_offset: int = 0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class IngestionResult(BaseModel):
    """Outcome of ingesting a single document."""

    document_id: str
    source_filename: str
    num_chunks: int = 0
    status: str = "success"  # success | skipped | failed
    message: str = ""


class DocumentSummary(BaseModel):
    """A document as listed in the knowledge base."""

    document_id: str
    source_filename: str
    num_chunks: int = 0


class DeleteResult(BaseModel):
    """Result of deleting a document from the knowledge base."""

    document_id: str
    removed_chunks: int
