"""Chat (question answering) endpoint: ``POST /api/chat/ask``.

Request:
    {"question": "...", "top_k": 3}   # top_k is optional
Response:
    {"answer": "...", "sources": [...], "retrieved_chunks": 3, "elapsed_ms": ...}
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_rag_service
from app.schemas.chat import AnswerResponse, QuestionRequest
from app.services.rag_service import RagService

router = APIRouter()


@router.post("/ask", response_model=AnswerResponse)
def ask(
    request: QuestionRequest,
    rag: RagService = Depends(get_rag_service),
) -> AnswerResponse:
    return rag.ask_question(request.question, top_k=request.top_k)
