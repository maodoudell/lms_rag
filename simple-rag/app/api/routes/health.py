"""Health check endpoint: ``GET /api/health``.

Reports the status of three subsystems so you can tell at a glance whether the
app is fully operational:
    - Ollama connectivity (can we reach the daemon?)
    - configured models present (are qwen3 and bge-m3 pulled?)
    - vector database (is ChromaDB responding, how many chunks?)
Overall status is "ok" only if every component is "ok", else "degraded".
"""

from __future__ import annotations

import ollama
from fastapi import APIRouter, Depends

from app.api.deps import get_vector_store
from app.core.config import Settings, get_settings
from app.schemas.health import ComponentStatus, HealthResponse
from app.services.vector_store import VectorStore

router = APIRouter()


def _model_available(configured_name: str, listed_names: list[str]) -> bool:
    """A configured model is available if its exact name is listed, or (when no
    tag was given) its ':latest' variant is listed (Ollama appends ':latest')."""
    if configured_name in listed_names:
        return True
    if ":" not in configured_name and f"{configured_name}:latest" in listed_names:
        return True
    return False


@router.get("/health", response_model=HealthResponse)
def health(
    settings: Settings = Depends(get_settings),
    vector_store: VectorStore = Depends(get_vector_store),
) -> HealthResponse:
    # --- Ollama connectivity ---
    listed_names: list[str] = []
    try:
        client = ollama.Client(host=settings.ollama_base_url)
        listed_names = [m.model for m in client.list().models]
        ollama_status = ComponentStatus(
            status="ok", detail=f"reachable, {len(listed_names)} model(s)"
        )
    except Exception as exc:  # unreachable / not running
        ollama_status = ComponentStatus(status="error", detail=f"unreachable: {exc}")

    # --- configured models present ---
    if ollama_status.status != "ok":
        models_status = ComponentStatus(
            status="error", detail="cannot verify (Ollama unreachable)"
        )
    else:
        missing = [
            m
            for m in (settings.ollama_llm_model, settings.ollama_embedding_model)
            if not _model_available(m, listed_names)
        ]
        models_status = ComponentStatus(
            status="ok" if not missing else "error",
            detail=(
                "all configured models available"
                if not missing
                else f"missing: {', '.join(missing)}"
            ),
        )

    # --- vector database ---
    try:
        count = vector_store.count()
        vector_status = ComponentStatus(
            status="ok",
            detail=f"{count} chunk(s) in '{settings.chroma_collection_name}'",
        )
    except Exception as exc:
        vector_status = ComponentStatus(status="error", detail=f"error: {exc}")

    overall = (
        "ok"
        if all(
            c.status == "ok"
            for c in (ollama_status, models_status, vector_status)
        )
        else "degraded"
    )
    return HealthResponse(
        status=overall,
        ollama=ollama_status,
        models=models_status,
        vector_db=vector_status,
    )
