"""FastAPI dependency providers.

Why this exists:
    Services are expensive to construct (Ollama client, ChromaDB client), so
    each provider is cached as a process-wide singleton via ``functools.lru_cache``.
    The embedding service and vector store are *shared* between the ingestion and
    RAG services so the whole app uses a single Ollama client and a single
    ChromaDB client (avoids duplicate connections / locks).

Usage in routes:
    @router.get("...")
    def handler(svc: VectorStore = Depends(get_vector_store)): ...
"""

from __future__ import annotations

from functools import lru_cache

from app.core.config import Settings, get_settings
from app.services.document_loader import DocumentLoader
from app.services.embedding_service import EmbeddingService
from app.services.ingestion_service import IngestionService
from app.services.rag_service import RagService
from app.services.text_splitter import TextSplitter
from app.services.vector_store import VectorStore


@lru_cache
def get_embedding_service() -> EmbeddingService:
    return EmbeddingService(get_settings())


@lru_cache
def get_vector_store() -> VectorStore:
    return VectorStore(get_settings())


@lru_cache
def get_ingestion_service() -> IngestionService:
    settings = get_settings()
    return IngestionService(
        DocumentLoader(),
        TextSplitter(
            chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap
        ),
        get_embedding_service(),
        get_vector_store(),
    )


@lru_cache
def get_rag_service() -> RagService:
    return RagService(get_settings(), get_embedding_service(), get_vector_store())
