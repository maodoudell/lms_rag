"""Document management endpoints (``/api/documents``).

Routes:
    POST   /api/documents/upload              upload + ingest a file (multipart)
    GET    /api/documents                     list ingested documents
    GET    /api/documents/{document_id}        get one document's summary
    DELETE /api/documents/{document_id}        delete a document's chunks
    POST   /api/documents/{document_id}/reindex  re-ingest the stored source file

Uploaded source files are persisted under ``documents/`` so they can be
re-indexed later without re-uploading. Reindex is therefore only available for
documents that were uploaded through this API (not those ingested via the CLI).
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_ingestion_service, get_settings
from app.core.config import Settings
from app.core.exceptions import DocumentLoadError
from app.schemas.document import DeleteResult, DocumentSummary, IngestionResult
from app.services.document_loader import SUPPORTED_EXTENSIONS, slugify
from app.services.ingestion_service import IngestionService

router = APIRouter()


def _find_stored_file(documents_dir: Path, document_id: str) -> Path | None:
    """Find a persisted source file whose slug matches ``document_id``."""
    if not documents_dir.is_dir():
        return None
    for path in sorted(documents_dir.iterdir()):
        if (
            path.is_file()
            and path.suffix.lower() in SUPPORTED_EXTENSIONS
            and slugify(path.name) == document_id
        ):
            return path
    return None


@router.post("/upload", response_model=IngestionResult, status_code=status.HTTP_201_CREATED)
async def upload(
    file: UploadFile = File(...),
    ingestion: IngestionService = Depends(get_ingestion_service),
    settings: Settings = Depends(get_settings),
) -> IngestionResult:
    # --- validate (DocumentLoadError -> 400) ---
    filename = file.filename or "upload"
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise DocumentLoadError(
            f"Unsupported file type '{ext}'. Supported: {', '.join(SUPPORTED_EXTENSIONS)}"
        )
    content = await file.read()
    if len(content) > settings.max_upload_size_bytes:
        raise DocumentLoadError(
            f"File too large: {len(content)} bytes (max {settings.max_upload_size_mb} MB)."
        )
    if not content:
        raise DocumentLoadError("Uploaded file is empty.")

    # --- persist the source so it can be re-indexed later ---
    save_dir = settings.documents_dir
    save_dir.mkdir(parents=True, exist_ok=True)
    (save_dir / filename).write_bytes(content)

    # --- ingest (blocking) in a threadpool so we don't stall the event loop ---
    return await run_in_threadpool(ingestion.ingest_upload_strict, filename, content)


@router.get("", response_model=list[DocumentSummary])
def list_documents(
    ingestion: IngestionService = Depends(get_ingestion_service),
) -> list[DocumentSummary]:
    return [DocumentSummary(**d) for d in ingestion.list_documents()]


@router.get("/{document_id}", response_model=DocumentSummary)
def get_document(
    document_id: str,
    ingestion: IngestionService = Depends(get_ingestion_service),
) -> DocumentSummary:
    for d in ingestion.list_documents():
        if d["document_id"] == document_id:
            return DocumentSummary(**d)
    raise HTTPException(status_code=404, detail=f"Document '{document_id}' not found.")


@router.delete("/{document_id}", response_model=DeleteResult)
def delete_document(
    document_id: str,
    ingestion: IngestionService = Depends(get_ingestion_service),
    settings: Settings = Depends(get_settings),
) -> DeleteResult:
    removed = ingestion.delete_document(document_id)
    if removed == 0:
        raise HTTPException(status_code=404, detail=f"Document '{document_id}' not found.")
    path = _find_stored_file(settings.documents_dir, document_id)
    if path and path.exists():
        path.unlink(missing_ok=True)
    return DeleteResult(document_id=document_id, removed_chunks=removed)


@router.post("/{document_id}/reindex", response_model=IngestionResult)
def reindex_document(
    document_id: str,
    ingestion: IngestionService = Depends(get_ingestion_service),
    settings: Settings = Depends(get_settings),
) -> IngestionResult:
    path = _find_stored_file(settings.documents_dir, document_id)
    if path is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"No stored source file for document '{document_id}'. "
                "Reindex is only available for documents uploaded via the API."
            ),
        )
    return ingestion.reindex_file(path)
