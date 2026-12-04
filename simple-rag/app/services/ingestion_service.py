"""Ingestion service: orchestrates loader -> splitter -> embedding -> store.

Why this exists:
    Each lower-level service does one thing (parse, chunk, embed, store). This
    service wires them into a single pipeline and adds the things only an
    orchestrator knows: idempotency, statistics, batched embedding, and a clean
    status result. Keeping orchestration out of the individual services keeps
    them reusable and independently testable.

Two flavours of the same pipeline:
    - *resilient* (``ingest_file`` / ``ingest_upload`` / ``ingest_directory``):
      never raises; returns an ``IngestionResult`` with ``status="failed"`` on
      error. Used by the CLI so a bad file doesn't abort a whole directory batch.
    - *strict* (``ingest_upload_strict`` / ``ingest_document`` / ``reindex_file``):
      raises typed errors (``DocumentLoadError`` / ``EmbeddingError`` /
      ``VectorStoreError``). Used by the API so the exception handlers can map
      them to the correct HTTP status codes.

Idempotency:
    Chunks have stable IDs (``{document_id}_{index:03d}``) and the vector store
    uses upsert. Re-ingesting the same document overwrites the old vectors
    instead of creating duplicates.

Re-indexing:
    ``reindex_file`` deletes the document's existing chunks first, then
    re-ingests. Deleting first matters when the new version is *shorter*: upsert
    alone would leave stale trailing chunks behind. The trade-off is that if
    re-ingestion fails after the delete, the document is gone (acceptable here).
"""

from __future__ import annotations

from pathlib import Path

from app.core.exceptions import IngestionError
from app.core.logging import get_logger
from app.schemas.document import Document, IngestionResult
from app.services.document_loader import DocumentLoader, SUPPORTED_EXTENSIONS
from app.services.embedding_service import EmbeddingService
from app.services.text_splitter import TextSplitter
from app.services.vector_store import VectorStore

logger = get_logger(__name__)


class IngestionService:
    def __init__(
        self,
        loader: DocumentLoader,
        splitter: TextSplitter,
        embedding_service: EmbeddingService,
        vector_store: VectorStore,
    ):
        self.loader = loader
        self.splitter = splitter
        self.embedding_service = embedding_service
        self.vector_store = vector_store

    # ---- resilient (CLI) -------------------------------------------------
    # These never raise; they return a failed IngestionResult on error.

    def ingest_file(self, file_path: str | Path) -> IngestionResult:
        path = Path(file_path)
        try:
            document = self.loader.load_file(path)
        except Exception as exc:
            logger.error("Failed to load '%s': %s", path.name, exc)
            return IngestionResult(
                document_id="",
                source_filename=path.name,
                num_chunks=0,
                status="failed",
                message=str(exc),
            )
        return self._safe_ingest(document)

    def ingest_upload(
        self, filename: str, content: bytes, content_type: str | None = None
    ) -> IngestionResult:
        try:
            document = self.loader.load_upload(filename, content, content_type)
        except Exception as exc:
            logger.error("Failed to load upload '%s': %s", filename, exc)
            return IngestionResult(
                document_id="",
                source_filename=filename,
                num_chunks=0,
                status="failed",
                message=str(exc),
            )
        return self._safe_ingest(document)

    def _safe_ingest(self, document: Document) -> IngestionResult:
        try:
            return self.ingest_document(document)
        except Exception as exc:
            logger.error("Ingestion failed for '%s': %s", document.source_filename, exc)
            return IngestionResult(
                document_id=document.id,
                source_filename=document.source_filename,
                num_chunks=0,
                status="failed",
                message=str(exc),
            )

    def ingest_directory(self, dir_path: str | Path) -> list[IngestionResult]:
        directory = Path(dir_path)
        if not directory.is_dir():
            raise IngestionError(f"Not a directory: {directory}")
        results: list[IngestionResult] = []
        for path in sorted(directory.iterdir()):
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
                results.append(self.ingest_file(path))
        return results

    # ---- strict (API) ----------------------------------------------------
    # These raise typed errors so callers can map them to HTTP codes.

    def ingest_upload_strict(
        self, filename: str, content: bytes, content_type: str | None = None
    ) -> IngestionResult:
        document = self.loader.load_upload(filename, content, content_type)
        return self.ingest_document(document)

    def ingest_document(self, document: Document) -> IngestionResult:
        """Core pipeline. Raises EmbeddingError / VectorStoreError on failure."""
        chunks = self.splitter.split(document)
        if not chunks:
            return IngestionResult(
                document_id=document.id,
                source_filename=document.source_filename,
                num_chunks=0,
                status="skipped",
                message="No text content to chunk.",
            )

        # Batch-embed all chunks in a single Ollama call.
        embeddings = self.embedding_service.embed_batch(
            [c.content for c in chunks]
        )  # raises EmbeddingError

        # Idempotent upsert (stable chunk IDs) -> re-ingest overwrites cleanly.
        self.vector_store.upsert(chunks, embeddings)  # raises VectorStoreError

        logger.info("Ingested '%s': %d chunk(s).", document.source_filename, len(chunks))
        return IngestionResult(
            document_id=document.id,
            source_filename=document.source_filename,
            num_chunks=len(chunks),
            status="success",
            message=f"Ingested {len(chunks)} chunk(s).",
        )

    # ---- management ------------------------------------------------------

    def delete_document(self, document_id: str) -> int:
        return self.vector_store.delete_document(document_id)

    def reindex_file(self, file_path: str | Path) -> IngestionResult:
        """Re-load and re-ingest a file, deleting old chunks first. Raises on error."""
        document = self.loader.load_file(file_path)  # raises DocumentLoadError
        # Drop old chunks first so a shorter new version leaves no stale chunks.
        self.vector_store.delete_document(document.id)
        return self.ingest_document(document)  # raises EmbeddingError/VectorStoreError

    def list_documents(self) -> list[dict]:
        return self.vector_store.list_documents()
