"""Document loader: turn raw files into structured ``Document`` objects.

Supported types: .txt, .md, .pdf, .docx

Why this is separate from chunking:
    Extraction and chunking are different concerns. Extraction deals with file
    formats, encodings, and parsers; chunking deals with size limits for
    retrieval. Splitting them keeps each piece simple and independently testable.

Error handling:
    - missing file          -> :class:`DocumentLoadError`
    - unsupported extension -> :class:`DocumentLoadError`
    - extraction failure    -> :class:`DocumentLoadError` (wraps the underlying error)
    - empty document        -> :class:`DocumentLoadError` (no text to chunk)
"""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import List, Optional

from app.core.exceptions import DocumentLoadError
from app.core.logging import get_logger
from app.schemas.document import Document

logger = get_logger(__name__)

SUPPORTED_EXTENSIONS: List[str] = [".txt", ".md", ".markdown", ".pdf", ".docx"]


def slugify(filename: str) -> str:
    """Derive a stable document id from a filename.

    Example: "student_guide.txt" -> "student_guide"
    Falls back to "document" if the result would be empty.
    """
    stem = Path(filename).stem.lower()
    slug = re.sub(r"[^a-z0-9._-]+", "_", stem).strip("_")
    return slug or "document"


class DocumentLoader:
    """Loads supported file types into :class:`Document` objects."""

    # ---- public API -------------------------------------------------------

    def load_file(self, file_path: str | Path) -> Document:
        """Load a document from a path on disk."""
        path = Path(file_path)
        if not path.exists():
            raise DocumentLoadError(f"File not found: {path}")
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise DocumentLoadError(
                f"Unsupported file type '{path.suffix}'. "
                f"Supported: {', '.join(SUPPORTED_EXTENSIONS)}"
            )
        text = self._extract_from_path(path)
        return self._build_document(path.name, text, path.suffix.lower())

    def load_upload(
        self, filename: str, content: bytes, content_type: Optional[str] = None
    ) -> Document:
        """Load a document from in-memory bytes (e.g. an HTTP upload)."""
        ext = Path(filename).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise DocumentLoadError(
                f"Unsupported file type '{ext}'. Supported: {', '.join(SUPPORTED_EXTENSIONS)}"
            )
        text = self._extract_from_bytes(filename, content, ext)
        return self._build_document(filename, text, ext)

    # ---- building / validation -------------------------------------------

    def _build_document(self, filename: str, text: str, ext: str) -> Document:
        if not text or not text.strip():
            raise DocumentLoadError(
                f"Document '{filename}' is empty or contains no extractable text."
            )
        text = text.strip()
        return Document(
            id=slugify(filename),
            source_filename=filename,
            content=text,
            file_type=ext.lstrip(".") or "txt",
            char_count=len(text),
        )

    # ---- path-based extraction -------------------------------------------

    def _extract_from_path(self, path: Path) -> str:
        ext = path.suffix.lower()
        if ext in (".txt", ".md", ".markdown"):
            return self._extract_text_file(path)
        if ext == ".pdf":
            return self._extract_pdf(path, lambda p: p)
        if ext == ".docx":
            return self._extract_docx(path, lambda p: p)
        raise DocumentLoadError(f"Unsupported file type: {ext} ({path.name})")

    # ---- bytes-based extraction -----------------------------------------

    def _extract_from_bytes(self, filename: str, content: bytes, ext: str) -> str:
        if ext in (".txt", ".md", ".markdown"):
            return self._decode_bytes(filename, content)
        if ext == ".pdf":
            return self._extract_pdf(io.BytesIO(content), lambda buf: buf)
        if ext == ".docx":
            return self._extract_docx(io.BytesIO(content), lambda buf: buf)
        raise DocumentLoadError(f"Unsupported file type: {ext}")

    # ---- format-specific helpers ----------------------------------------

    def _extract_text_file(self, path: Path) -> str:
        # Try a few common encodings; fall back to latin-1 which never fails.
        for enc in ("utf-8", "utf-8-sig", "latin-1"):
            try:
                return path.read_text(encoding=enc)
            except UnicodeDecodeError:
                continue
        raise DocumentLoadError(f"Could not decode text file: {path.name}")

    def _decode_bytes(self, filename: str, content: bytes) -> str:
        for enc in ("utf-8", "utf-8-sig", "latin-1"):
            try:
                return content.decode(enc)
            except UnicodeDecodeError:
                continue
        raise DocumentLoadError(f"Could not decode uploaded file: {filename}")

    def _extract_pdf(self, source, opener) -> str:
        try:
            from pypdf import PdfReader
        except ImportError as exc:  # pragma: no cover - dependency is in requirements
            raise DocumentLoadError("pypdf is not installed; cannot parse PDF.") from exc
        try:
            reader = PdfReader(opener(source))
            parts: List[str] = []
            for page in reader.pages:
                page_text = page.extract_text() or ""
                if page_text:
                    parts.append(page_text)
            return "\n".join(parts)
        except Exception as exc:
            raise DocumentLoadError(f"Failed to read PDF: {exc}") from exc

    def _extract_docx(self, source, opener) -> str:
        try:
            import docx  # python-docx
        except ImportError as exc:  # pragma: no cover - dependency is in requirements
            raise DocumentLoadError(
                "python-docx is not installed; cannot parse DOCX."
            ) from exc
        try:
            doc = docx.Document(opener(source))
            return "\n".join(p.text for p in doc.paragraphs if p.text)
        except Exception as exc:
            raise DocumentLoadError(f"Failed to read DOCX: {exc}") from exc
