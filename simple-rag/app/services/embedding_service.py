"""Embedding service: wraps Ollama's embedding API (bge-m3).

Why it's separate from the vector store:
    Embedding (text -> vector) and storage (ChromaDB) are different
    responsibilities. Decoupling them means we can swap the embedding model or the
    vector database independently, and unit-test embeddings without a database.

What this does:
    - embed a single text (with a small in-memory cache so the same question
      isn't re-embedded)
    - embed a batch of texts in a single Ollama call (Ollama's embed endpoint
      accepts a list of inputs natively)
    - validate that every returned vector has the same dimension
    - translate Ollama errors into :class:`EmbeddingError`
"""

from __future__ import annotations

from typing import List, Optional, Sequence

import ollama

from app.core.config import Settings
from app.core.exceptions import EmbeddingError
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmbeddingService:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._model = settings.ollama_embedding_model
        self._client = ollama.Client(host=settings.ollama_base_url)
        self._dimension: Optional[int] = None
        self._cache: dict[str, List[float]] = {}

    def embed(self, text: str) -> List[float]:
        """Embed a single text. Cached by exact text match."""
        if not text or not text.strip():
            raise EmbeddingError("Cannot embed empty text.")
        cached = self._cache.get(text)
        if cached is not None:
            return cached
        vectors = self.embed_batch([text])
        vector = vectors[0]
        self._cache[text] = vector
        return vector

    def embed_batch(self, texts: Sequence[str]) -> List[List[float]]:
        """Embed multiple texts in a single Ollama call."""
        if not texts:
            return []
        inputs = list(texts)
        try:
            logger.info("Embedding %d text(s) with '%s'.", len(inputs), self._model)
            response = self._client.embed(model=self._model, input=inputs)
        except ollama.ResponseError as exc:
            # HTTP-level error from Ollama (e.g. model not found, bad request).
            raise EmbeddingError(
                f"Ollama embedding request failed: {getattr(exc, 'error', exc)}"
            ) from exc
        except Exception as exc:
            # Connection refused, timeout, etc.
            raise EmbeddingError(
                f"Could not reach Ollama at {self._settings.ollama_base_url}: {exc}"
            ) from exc

        embeddings = response.embeddings or []
        if len(embeddings) != len(inputs):
            raise EmbeddingError(
                f"Embedding count mismatch: requested {len(inputs)}, "
                f"got {len(embeddings)}."
            )
        self._validate_dimension(embeddings)
        return embeddings

    def _validate_dimension(self, embeddings: List[List[float]]) -> None:
        if not embeddings:
            return
        dim = len(embeddings[0])
        if self._dimension is None:
            self._dimension = dim
            logger.info("Embedding dimension for '%s': %d.", self._model, dim)
        elif dim != self._dimension:
            raise EmbeddingError(
                f"Embedding dimension changed: expected {self._dimension}, got {dim}."
            )
