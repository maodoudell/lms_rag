"""Vector store: owns all ChromaDB operations.

Responsibilities:
    - create/retrieve a persistent collection
    - upsert chunks + embeddings + metadata (idempotent via stable chunk IDs)
    - similarity search (Top-K) with optional metadata filtering
    - delete a whole document's chunks
    - list ingested documents and report counts

Why it's separate from the embedding service:
    The vector store never *generates* embeddings; it only *receives* them. This
    keeps it focused on storage/retrieval and lets us unit-test it with dummy
    vectors (no Ollama needed).

Similarity vs distance (important!):
    ChromaDB returns *distances*, not similarities. Higher distance means *less*
    similar, not more. For the cosine metric a distance of 0 means identical, so
    we convert to a similarity in [0, 1] with ``similarity = 1 - distance``. We
    never expose a raw distance as if it were a relevance score.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import chromadb

from app.core.config import Settings
from app.core.exceptions import VectorStoreError
from app.core.logging import get_logger
from app.schemas.document import DocumentChunk

logger = get_logger(__name__)


@dataclass
class RetrievedChunk:
    """A chunk returned from a similarity search, with its relevance score."""

    chunk_id: str
    document_id: str
    source_filename: str
    content: str
    distance: float
    similarity: float  # in [0, 1]; higher is more relevant


class VectorStore:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._metric = settings.chroma_distance_metric
        try:
            path = settings.chroma_db_resolved_path
            path.mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(path=str(path))
            self._collection = self._client.get_or_create_collection(
                name=settings.chroma_collection_name,
                metadata={"hnsw:space": self._metric},
            )
        except Exception as exc:
            raise VectorStoreError(f"Failed to initialize ChromaDB: {exc}") from exc
        logger.info(
            "Vector store ready: collection='%s' metric='%s' path='%s'.",
            settings.chroma_collection_name,
            self._metric,
            settings.chroma_db_resolved_path,
        )

    # ---- write ------------------------------------------------------------

    def upsert(
        self, chunks: List[DocumentChunk], embeddings: List[List[float]]
    ) -> None:
        """Idempotently store/overwrite chunks. Stable chunk IDs -> re-ingestion
        overwrites instead of duplicating."""
        if len(chunks) != len(embeddings):
            raise VectorStoreError("chunks and embeddings length mismatch")
        if not chunks:
            return
        ids = [c.id for c in chunks]
        documents = [c.content for c in chunks]
        metadatas = [
            {
                "document_id": c.document_id,
                "source_filename": c.source_filename,
                "chunk_index": c.chunk_index,
                "char_count": len(c.content),
            }
            for c in chunks
        ]
        try:
            self._collection.upsert(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas,
            )
        except Exception as exc:
            raise VectorStoreError(f"Failed to upsert chunks: {exc}") from exc
        logger.info(
            "Upserted %d chunk(s) into '%s'.",
            len(chunks),
            self._settings.chroma_collection_name,
        )

    # ---- read -------------------------------------------------------------

    def query(
        self,
        query_embedding: List[float],
        top_k: int,
        where: Optional[Dict] = None,
    ) -> List[RetrievedChunk]:
        """Return the Top-K most similar chunks for a query vector."""
        try:
            result = self._collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where=where,
            )
        except Exception as exc:
            raise VectorStoreError(f"Vector query failed: {exc}") from exc
        return self._parse_query_result(result)

    def _parse_query_result(self, result: Dict) -> List[RetrievedChunk]:
        # ChromaDB returns lists-of-lists (one inner list per query vector).
        # We always query one vector at a time, so we read index 0.
        ids = result.get("ids") or [[]]
        if not ids or not ids[0]:
            return []
        distances = (result.get("distances") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        documents = (result.get("documents") or [[]])[0]

        out: List[RetrievedChunk] = []
        for cid, dist, meta, doc in zip(ids[0], distances, metadatas, documents):
            out.append(
                RetrievedChunk(
                    chunk_id=cid,
                    document_id=(meta or {}).get("document_id", ""),
                    source_filename=(meta or {}).get("source_filename", ""),
                    content=doc or "",
                    distance=float(dist),
                    similarity=self._distance_to_similarity(float(dist)),
                )
            )
        return out

    def _distance_to_similarity(self, distance: float) -> float:
        """Convert a ChromaDB distance into a [0, 1] similarity (higher = better)."""
        if self._metric == "cosine":
            return max(0.0, 1.0 - distance)
        if self._metric == "l2":
            # smaller l2 distance => higher similarity; bounded in (0, 1].
            return 1.0 / (1.0 + max(0.0, distance))
        if self._metric == "ip":
            # inner product: for normalized vectors higher is better; clip to [0, 1].
            return max(0.0, min(1.0, distance))
        return max(0.0, 1.0 - distance)

    # ---- document management ----------------------------------------------

    def get_document_chunk_ids(self, document_id: str) -> List[str]:
        try:
            res = self._collection.get(where={"document_id": document_id})
        except Exception as exc:
            raise VectorStoreError(f"get failed: {exc}") from exc
        return list(res.get("ids", []))

    def delete_document(self, document_id: str) -> int:
        """Delete all chunks belonging to a document. Returns the count removed."""
        count = len(self.get_document_chunk_ids(document_id))
        if count == 0:
            return 0
        try:
            self._collection.delete(where={"document_id": document_id})
        except Exception as exc:
            raise VectorStoreError(f"delete failed: {exc}") from exc
        logger.info("Deleted %d chunk(s) for document '%s'.", count, document_id)
        return count

    def list_documents(self) -> List[Dict]:
        """Return one entry per ingested document with its chunk count."""
        try:
            res = self._collection.get()
        except Exception as exc:
            raise VectorStoreError(f"list failed: {exc}") from exc
        ids = res.get("ids", [])
        metadatas = res.get("metadatas", [])
        seen: Dict[str, Dict] = {}
        for meta in metadatas:
            did = (meta or {}).get("document_id")
            if not did:
                continue
            entry = seen.setdefault(
                did,
                {
                    "document_id": did,
                    "source_filename": (meta or {}).get("source_filename", ""),
                    "num_chunks": 0,
                },
            )
            entry["num_chunks"] += 1
        return list(seen.values())

    def count(self) -> int:
        try:
            return self._collection.count()
        except Exception as exc:
            raise VectorStoreError(f"count failed: {exc}") from exc
