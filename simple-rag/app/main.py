"""FastAPI application entrypoint.

Wire-up:
    - configures logging once at import time
    - registers exception handlers that map our typed exceptions to HTTP codes:
        DocumentLoadError  -> 400 (bad file / unsupported type / too large / empty)
        EmbeddingError     -> 503 (Ollama unreachable / model missing)
        RagServiceError    -> 503 (LLM generation / retrieval failure)
        VectorStoreError   -> 500 (ChromaDB failure)
        IngestionError     -> 500
        RagError (base)    -> 500 (catch-all for our domain errors)
      Starlette walks the MRO, so the most specific handler wins.
    - mounts the route modules under /api

Run:
    uvicorn app.main:app --reload --app-dir simple-rag
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import chat, documents, health
from app.core.exceptions import (
    DocumentLoadError,
    EmbeddingError,
    IngestionError,
    RagError,
    RagServiceError,
    VectorStoreError,
)
from app.core.logging import get_logger, setup_logging

setup_logging()
logger = get_logger("app.main")

app = FastAPI(
    title="Simple Local RAG",
    version="0.1.0",
    description=(
        "A beginner-friendly Retrieval-Augmented Generation app running fully "
        "locally with Ollama (qwen3 + bge-m3) and ChromaDB. No cloud LLM APIs."
    ),
)

# Allow the React dev server (port 5173) and any localhost origin to call the API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- exception -> HTTP status mapping -------------------------------------


def _error_response(exc: Exception, status_code: int) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"detail": str(exc), "error_type": type(exc).__name__},
    )


@app.exception_handler(DocumentLoadError)
async def _document_load_error(_: Request, exc: DocumentLoadError) -> JSONResponse:
    return _error_response(exc, 400)


@app.exception_handler(EmbeddingError)
async def _embedding_error(_: Request, exc: EmbeddingError) -> JSONResponse:
    return _error_response(exc, 503)


@app.exception_handler(RagServiceError)
async def _rag_service_error(_: Request, exc: RagServiceError) -> JSONResponse:
    return _error_response(exc, 503)


@app.exception_handler(VectorStoreError)
async def _vector_store_error(_: Request, exc: VectorStoreError) -> JSONResponse:
    return _error_response(exc, 500)


@app.exception_handler(IngestionError)
async def _ingestion_error(_: Request, exc: IngestionError) -> JSONResponse:
    return _error_response(exc, 500)


@app.exception_handler(RagError)
async def _rag_error(_: Request, exc: RagError) -> JSONResponse:
    # Catch-all for any RagError subclass without a specific handler.
    return _error_response(exc, 500)


# --- routes ---------------------------------------------------------------


@app.get("/", include_in_schema=False)
def root() -> dict:
    return {"name": "Simple Local RAG", "docs": "/docs", "health": "/api/health"}


app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(documents.router, prefix="/api/documents", tags=["documents"])
app.include_router(chat.router, prefix="/api/chat", tags=["chat"])
