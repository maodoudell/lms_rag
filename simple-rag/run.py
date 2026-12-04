"""Command-line interface for the Simple Local RAG app (Phase 2).

Examples
--------
    # Ingest the bundled sample documents
    python run.py ingest

    # Ingest a specific file or directory
    python run.py ingest path/to/file_or_dir

    # Ask one question and print the answer + sources
    python run.py ask "How can students join a class?"

    # Interactive question loop (type 'exit' or a blank line to quit)
    python run.py chat

    # Manage the knowledge base
    python run.py list
    python run.py delete student_guide

Run from the simple-rag directory with the virtual environment activated.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.core.config import get_settings
from app.core.exceptions import RagError
from app.core.logging import get_logger, setup_logging

# services
from app.services.document_loader import DocumentLoader
from app.services.embedding_service import EmbeddingService
from app.services.ingestion_service import IngestionService
from app.services.rag_service import RagService
from app.services.text_splitter import TextSplitter
from app.services.vector_store import VectorStore

setup_logging()
logger = get_logger("run")

PROJECT_ROOT = Path(__file__).resolve().parent
SAMPLE_DOCS = PROJECT_ROOT / "sample_documents"


def build_services():
    """Construct the service graph once and share single embedding/vector-store
    instances across ingestion and RAG (one Ollama client, one ChromaDB client)."""
    settings = get_settings()
    loader = DocumentLoader()
    splitter = TextSplitter(
        chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap
    )
    embedding_service = EmbeddingService(settings)
    vector_store = VectorStore(settings)
    ingestion = IngestionService(loader, splitter, embedding_service, vector_store)
    rag = RagService(settings, embedding_service, vector_store)
    return ingestion, rag, vector_store


# ---- command handlers ------------------------------------------------------


def cmd_ingest(args: argparse.Namespace) -> int:
    target = Path(args.path) if args.path else SAMPLE_DOCS
    ingestion, _, _ = build_services()
    if target.is_dir():
        results = ingestion.ingest_directory(target)
        _print_results(results, target_name=str(target))
    elif target.is_file():
        result = ingestion.ingest_file(target)
        _print_results([result], target_name=target.name)
    else:
        print(f"Path not found: {target}")
        return 1
    return 0


def cmd_ask(args: argparse.Namespace) -> int:
    _, rag, _ = build_services()
    _ask_and_print(rag, args.question)
    return 0


def cmd_chat(args: argparse.Namespace) -> int:
    _, rag, vector_store = build_services()
    if vector_store.count() == 0:
        print("Knowledge base is empty. Run 'python run.py ingest' first.")
        print("Hint: 'python run.py ingest' ingests the bundled sample_documents/.\n")
    print("Interactive RAG. Type a question and press Enter. Type 'exit' or a blank line to quit.\n")
    while True:
        try:
            question = input("question> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not question or question.lower() in {"exit", "quit"}:
            break
        _ask_and_print(rag, question)
        print()
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    _, _, vector_store = build_services()
    docs = vector_store.list_documents()
    if not docs:
        print("Knowledge base is empty.")
        return 0
    print(f"Documents in '{get_settings().chroma_collection_name}' "
          f"({vector_store.count()} total chunks):\n")
    for d in docs:
        print(f"  - {d['document_id']:<24} {d['source_filename']:<28} {d['num_chunks']} chunk(s)")
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    ingestion, _, vector_store = build_services()
    removed = ingestion.delete_document(args.document_id)
    print(f"Deleted {removed} chunk(s) for document '{args.document_id}'.")
    return 0


# ---- helpers ---------------------------------------------------------------


def _ask_and_print(rag: RagService, question: str) -> None:
    try:
        result = rag.ask_question(question)
    except RagError as exc:
        print(f"Error: {exc}")
        return
    print("\nAnswer:")
    print(result.answer)
    print(f"\n(retrieved_chunks={result.retrieved_chunks}, elapsed={result.elapsed_ms} ms)")
    if result.sources:
        print("\nSources:")
        for i, s in enumerate(result.sources, start=1):
            preview = s.content.replace("\n", " ")
            if len(preview) > 120:
                preview = preview[:117] + "..."
            print(f"  [{i}] {s.document_name} :: {s.chunk_id} "
                  f"(relevance={s.relevance_score:.3f})")
            print(f"      {preview}")


def _print_results(results, target_name: str) -> None:
    print(f"Ingestion results for '{target_name}':\n")
    for r in results:
        marker = {"success": "OK", "skipped": "SKIP", "failed": "FAIL"}.get(r.status, r.status)
        print(f"  [{marker}] {r.source_filename:<28} chunks={r.num_chunks:<3} {r.message}")
    total = sum(r.num_chunks for r in results if r.status == "success")
    print(f"\nTotal new chunks: {total}")


# ---- argument parsing ------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Simple Local RAG (Ollama + ChromaDB). Run from the simple-rag directory."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_ingest = sub.add_parser("ingest", help="Ingest a file or directory (default: sample_documents/).")
    p_ingest.add_argument("path", nargs="?", default=None, help="File or directory to ingest.")
    p_ingest.set_defaults(func=cmd_ingest)

    p_ask = sub.add_parser("ask", help="Ask a single question.")
    p_ask.add_argument("question", help="The question to ask.")
    p_ask.set_defaults(func=cmd_ask)

    p_chat = sub.add_parser("chat", help="Interactive question loop.")
    p_chat.set_defaults(func=cmd_chat)

    p_list = sub.add_parser("list", help="List ingested documents.")
    p_list.set_defaults(func=cmd_list)

    p_delete = sub.add_parser("delete", help="Delete a document's chunks by document id.")
    p_delete.add_argument("document_id", help="Document id (e.g. student_guide).")
    p_delete.set_defaults(func=cmd_delete)

    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        return args.func(args)
    except RagError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
