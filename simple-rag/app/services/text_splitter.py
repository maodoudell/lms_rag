"""Text splitter: break a ``Document`` into overlapping chunks with stable IDs.

Why chunking matters in RAG:
    Embedding models encode a limited amount of text well. A whole long document
    collapses into one averaged vector that loses specificity, so retrieval
    returns "the whole doc" rather than "the exact sentence that answers the
    question". Splitting into smaller chunks lets us retrieve the *most
    relevant piece*.

Why overlap:
    A hard cut can split a sentence in half, losing the context that connects two
    chunks. Overlapping chunks (sharing the last N characters with the next
    chunk's first N) keeps that boundary context intact.

Algorithm (sliding window with end-trim):
    - Move a window of ``chunk_size`` characters across the text.
    - If the window is not at the end of the text, trim its end back to the last
      whitespace so we don't cut a word in the middle.
    - The next window starts ``chunk_overlap`` characters *before* the trimmed
      end. This guarantees exactly ``chunk_overlap`` characters of overlap and
      never skips any text (the next chunk's new content begins exactly where the
      previous one ended).

Stable IDs:
    Each chunk gets ``f"{document_id}_{index:03d}"``. Combined with ChromaDB's
    upsert this makes re-ingestion idempotent (the same chunk ID overwrites the
    old vector instead of creating a duplicate).
"""

from __future__ import annotations

from typing import List

from app.core.logging import get_logger
from app.schemas.document import Document, DocumentChunk

logger = get_logger(__name__)


class TextSplitter:
    """Character-based sliding-window splitter that respects word boundaries."""

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 100):
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive")
        if chunk_overlap < 0:
            raise ValueError("chunk_overlap cannot be negative")
        # Overlap must be strictly smaller than the window, otherwise the next
        # start would not advance and we'd loop forever.
        if chunk_overlap >= chunk_size:
            chunk_overlap = chunk_size - 1
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def split(self, document: Document) -> List[DocumentChunk]:
        text = document.content
        if not text or not text.strip():
            logger.info("Document '%s' has no text to chunk.", document.source_filename)
            return []

        chunks: List[DocumentChunk] = []
        n = len(text)
        start = 0
        index = 0

        while start < n:
            end = min(start + self.chunk_size, n)
            # Trim the end back to the last whitespace so we don't split a word.
            # Only when we are not already at the very end of the document.
            if end < n:
                boundary = self._last_boundary(text, start, end)
                if boundary > start:
                    end = boundary

            content = text[start:end].strip()
            if content:
                chunks.append(
                    DocumentChunk(
                        id=f"{document.id}_{index:03d}",
                        document_id=document.id,
                        source_filename=document.source_filename,
                        chunk_index=index,
                        content=content,
                        start_offset=start,
                        end_offset=end,
                        metadata={"source_filename": document.source_filename},
                    )
                )
                index += 1

            if end >= n:
                break

            # Next window starts `chunk_overlap` chars before `end`: exact overlap,
            # no gaps, no skips.
            next_start = end - self.chunk_overlap
            if next_start <= start:  # forward-progress guard
                next_start = start + 1
            start = next_start

        logger.info(
            "Split '%s' into %d chunk(s) (chunk_size=%d, overlap=%d).",
            document.source_filename,
            len(chunks),
            self.chunk_size,
            self.chunk_overlap,
        )
        return chunks

    @staticmethod
    def _last_boundary(text: str, start: int, end: int) -> int:
        """Return the index of the last whitespace within (start, end), or -1."""
        space = text.rfind(" ", start, end)
        newline = text.rfind("\n", start, end)
        return max(space, newline)
