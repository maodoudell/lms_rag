"""Centralized configuration.

Why this module exists:
    Every service needs runtime configuration (Ollama URL, model names, chunk
    size, Top-K, ...). If each module read environment variables directly we
    would have config scattered everywhere and no single place to change
    behaviour. This module is the *only* place that reads environment variables;
    everything else receives a :class:`Settings` object (dependency injection).

Configuration is loaded from a ``.env`` file next to the project root and/or
from process environment variables. Values fall back to sensible defaults so
the app runs even before a ``.env`` is created.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# simple-rag/app/core/config.py -> parents[2] == simple-rag/
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings, loaded once and injected into services."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Ollama runtime ---
    ollama_base_url: str = "http://localhost:11434"
    ollama_llm_model: str = "qwen3:1.7b"
    ollama_embedding_model: str = "bge-m3"

    # --- ChromaDB ---
    chroma_db_path: str = "./chroma_db"
    chroma_collection_name: str = "lms_documents"
    # cosine | l2 | ip  (cosine is the natural choice for normalized embeddings)
    chroma_distance_metric: str = "cosine"

    # --- Text chunking ---
    chunk_size: int = Field(500, ge=1)
    chunk_overlap: int = Field(100, ge=0)

    # --- Retrieval ---
    top_k: int = Field(3, ge=1)
    similarity_threshold: float = Field(0.30, ge=0.0, le=1.0)

    # --- API server ---
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    max_upload_size_mb: int = 20

    @property
    def chroma_db_resolved_path(self) -> Path:
        """The ChromaDB path resolved to an absolute location under the project."""
        path = Path(self.chroma_db_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def documents_dir(self) -> Path:
        """Directory where uploaded source files are persisted (for re-indexing)."""
        return PROJECT_ROOT / "documents"


@lru_cache
def get_settings() -> Settings:
    """Return a process-wide singleton :class:`Settings` instance."""
    return Settings()
