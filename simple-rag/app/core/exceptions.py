"""Domain-specific exception hierarchy.

Why this exists:
    A small set of exceptions lets the API layer (Phase 3) translate errors into
    proper HTTP status codes without catching broad ``Exception``. Each service
    raises a specific subclass so a caller can react precisely (e.g. treat an
    ``EmbeddingError`` as a 503 "Ollama unavailable" while treating a
    ``DocumentLoadError`` as a 400 "bad file").

All exceptions inherit from :class:`RagError`, so callers that only need
"did it work or not" can catch the base class.
"""

from __future__ import annotations


class RagError(Exception):
    """Base class for every error raised by this application."""


class ConfigError(RagError):
    """Configuration is invalid or missing."""


class DocumentLoadError(RagError):
    """A document could not be read or parsed."""


class EmbeddingError(RagError):
    """The embedding service (Ollama) failed (model missing, unreachable, ...)."""


class VectorStoreError(RagError):
    """A ChromaDB operation failed."""


class IngestionError(RagError):
    """The ingestion pipeline failed."""


class RagServiceError(RagError):
    """Question answering failed."""
