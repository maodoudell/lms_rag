"""Pydantic models for the health-check endpoint."""

from __future__ import annotations

from pydantic import BaseModel


class ComponentStatus(BaseModel):
    """Status of one subsystem (Ollama, models, vector DB)."""

    status: str  # "ok" | "error"
    detail: str = ""


class HealthResponse(BaseModel):
    """Overall health of the RAG application."""

    status: str  # "ok" | "degraded"
    ollama: ComponentStatus
    models: ComponentStatus
    vector_db: ComponentStatus
    version: str = "0.1.0"
