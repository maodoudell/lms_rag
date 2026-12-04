"""Pydantic models for the question-answering (chat) contract."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class QuestionRequest(BaseModel):
    """A question submitted to the RAG service / chat endpoint."""

    question: str = Field(..., min_length=1)
    top_k: Optional[int] = Field(default=None, ge=1)


class Source(BaseModel):
    """One retrieved chunk returned alongside an answer."""

    document_name: str
    chunk_id: str
    content: str
    relevance_score: float = Field(..., ge=0.0, le=1.0)


class AnswerResponse(BaseModel):
    """The answer produced by the RAG pipeline."""

    answer: str
    sources: List[Source] = Field(default_factory=list)
    retrieved_chunks: int = 0
    elapsed_ms: Optional[float] = None
