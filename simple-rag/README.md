# Simple Local RAG with Ollama

A beginner-friendly **Retrieval-Augmented Generation** application that runs
entirely on your local machine using [Ollama](https://ollama.com). No cloud LLM
APIs (no OpenAI, Anthropic, or Gemini).

> **Project status: Phase 3 complete + React web UI added.**
> Phase 1 set up the environment; Phase 2 implemented the document pipeline and
> RAG service behind a CLI; Phase 3 exposes everything as a REST API with
> Swagger UI. A React web front-end (`rag-web/`) now communicates with the API.
> Phase 4 will add tests and hardening, Phase 5 the full learning guide.

---

## React Web UI (`rag-web/`)

A Vite + React + TypeScript front-end that talks to the FastAPI backend.

### Features
- **Chat panel** — ask questions, see answers with sources and relevance scores
- **Document sidebar** — upload, list, delete, and reindex documents
- **Health badge** — live backend/Ollama/model status in the header
- **Suggested questions** — click to send without typing
- **Responsive** — tab layout on mobile, side-by-side on desktop

### Run the web UI

```powershell
cd D:\ai\lms_rag\rag-web
npm install        # first time only
npm run dev
```

Open **http://localhost:5173**. The Vite dev server proxies all `/api` calls to
`http://127.0.0.1:8000`, so the FastAPI backend must also be running.

---

## What is RAG? (one-paragraph version)

RAG combines **retrieval** with **generation**. Instead of asking a language
model a question "from memory" (which leads to hallucination), we first search a
local knowledge base for the most relevant text chunks, then hand those chunks
to the LLM as context and ask it to answer using only that context. The model's
job shrinks from "know everything" to "read these passages and answer."

---

## Architecture

Two pipelines share one vector database.

### Ingestion pipeline (write path — runs once per document)

```
Document → Extract text → Chunk → Embed (bge-m3) → ChromaDB
```

### Question answering pipeline (read path — runs per question)

```
Question → Embed (bge-m3) → Vector similarity search → Top-K chunks
        → Build prompt with context → Qwen3 (Ollama) → Answer + sources
```

We keep the two pipelines separate because they have different cost profiles:
ingestion is expensive (embeddings) and rare; querying is frequent and cheap.

### Component responsibilities

| Module | Responsibility |
|---|---|
| `app/core/config.py` | Single source of truth; loads `.env`. No other module reads env vars. |
| `app/core/logging.py` | Structured logging configuration shared across services. |
| `app/services/document_loader.py` | Parse txt/md/pdf/docx into structured `Document` objects; handle errors. |
| `app/services/text_splitter.py` | Split text into overlapping chunks with stable IDs. |
| `app/services/embedding_service.py` | Wrap `ollama.embed`; batch support; no ChromaDB coupling. |
| `app/services/vector_store.py` | Owns ChromaDB: upsert, query, delete, metadata filtering. |
| `app/services/ingestion_service.py` | Orchestrate loader → splitter → embedding → store; idempotent. |
| `app/services/rag_service.py` | Orchestrate embed question → retrieve → prompt → `ollama.chat`. |
| `app/api/routes/*` | Thin HTTP layer; validation via Pydantic; no business logic. |
| `app/schemas/*` | Pydantic request/response models. |

---

## Technology stack

| Technology | Purpose |
|---|---|
| Python 3.11+ | Main language |
| Ollama | Local LLM + embedding runtime |
| `qwen3:1.7b` | Text generation |
| `bge-m3` | Embedding generation |
| ChromaDB | Vector database |
| FastAPI | REST API |
| Pydantic | Request/response validation |
| Uvicorn | ASGI server |
| Pytest | Tests |

---

## Prerequisites

- **Windows 10/11** with PowerShell
- **Python 3.11, 3.12, or 3.13** recommended (3.14 may work but is bleeding edge;
  some native packages like `chromadb`'s dependencies may lack wheels)
- **Ollama** installed and the daemon running

Install Ollama from https://ollama.com if you don't have it, then start it:

```powershell
ollama serve
```

---

## Installation (Windows PowerShell)

```powershell
# from the workspace root: D:\ai\lms_rag
cd D:\ai\lms_rag

# create a virtual environment inside the project
python -m venv simple-rag\.venv

# activate it (PowerShell)
.\simple-rag\.venv\Scripts\Activate.ps1

# upgrade pip, then install dependencies
python -m pip install --upgrade pip
pip install -r simple-rag\requirements.txt

# pull the models (qwen3:1.7b ~1.3 GB; bge-m3 ~1.2 GB)
ollama pull qwen3:1.7b
ollama pull bge-m3

# create your local .env from the template
Copy-Item simple-rag\.env.example simple-rag\.env
```

If PowerShell blocks the activation script, allow it once for this session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Verify the models are available:

```powershell
ollama list
```

You should see `qwen3:1.7b` and `bge-m3`.

---

## Running the CLI (Phase 2)

> Full run instructions for both the CLI and the REST API (with examples) live
> in [`docs/RUNNING.md`](docs/RUNNING.md).

The command-line interface (`run.py`) drives the full pipeline. Run it from the
`simple-rag` directory using the venv's Python, with `ollama serve` running in
another terminal.

```powershell
cd D:\ai\lms_rag\simple-rag

# 1. Ingest documents (default: the bundled sample_documents/)
.\.venv\Scripts\python.exe run.py ingest
#    or a specific file / directory:
.\.venv\Scripts\python.exe run.py ingest path\to\file_or_dir

# 2. Ask one question and see the answer + sources
.\.venv\Scripts\python.exe run.py ask "How can students join a class?"

# 3. Interactive question loop (blank line or 'exit' to quit)
.\.venv\Scripts\python.exe run.py chat

# 4. Manage the knowledge base
.\.venv\Scripts\python.exe run.py list                  # list ingested docs
.\.venv\Scripts\python.exe run.py delete student_guide   # delete a doc's chunks
```

> Tip: activate the venv first (`.\.venv\Scripts\Activate.ps1`) and then use
> `python run.py ...` instead of the full venv path.

### Verified against the sample knowledge base

Ingesting `sample_documents/` and asking the spec's five questions:

| Question | Answer |
|---|---|
| How can students join a class? | Using a class code or QR code provided by their teacher. |
| Can parents approve homework? | Yes — parents can approve it or request a redo. |
| What can teachers do in the LMS? | Create/manage classes, assessments, review submissions, monitor scores. |
| How can teachers monitor student performance? | By tracking assessment scores. |
| How can students pay school fees? | "I do not have enough information…" (out-of-domain, handled safely). |

Each answer is returned with its source chunks and a cosine similarity score
(`similarity = 1 − distance`, in `[0, 1]`; higher is more relevant).

---

## Running the REST API (Phase 3)

A FastAPI app (`app/main.py`) exposes the pipeline over HTTP with auto-generated
Swagger UI. Run from the workspace root (it serves on `http://127.0.0.1:8000`):

```powershell
.\simple-rag\.venv\Scripts\uvicorn.exe app.main:app --reload --app-dir simple-rag
```

Open `http://127.0.0.1:8000/docs` for the interactive Swagger UI.

### Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | App + Ollama + models + vector DB status |
| `POST` | `/api/documents/upload` | Upload + ingest a file (multipart `file`) |
| `GET` | `/api/documents` | List ingested documents |
| `GET` | `/api/documents/{document_id}` | Get one document's summary |
| `DELETE` | `/api/documents/{document_id}` | Delete a document's chunks |
| `POST` | `/api/documents/{document_id}/reindex` | Re-ingest the stored source file |
| `POST` | `/api/chat/ask` | Ask a question (body: `{question, top_k?}`) |

### Examples

```powershell
# health
curl http://127.0.0.1:8000/api/health

# upload a document
curl -F "file=@sample_documents/student_guide.txt" http://127.0.0.1:8000/api/documents/upload

# list documents
curl http://127.0.0.1:8000/api/documents

# ask a question
curl -X POST http://127.0.0.1:8000/api/chat/ask `
  -H "Content-Type: application/json" `
  -d '{\"question\":\"Can parents approve homework?\",\"top_k\":3}'
```

### Error handling

Typed exceptions map to HTTP codes:
`DocumentLoadError` → 400 (bad/unsupported/empty/oversized file),
`EmbeddingError` / `RagServiceError` → 503 (Ollama unreachable or LLM failure),
`VectorStoreError` / `IngestionError` → 500. Validation errors (e.g. an empty
question) return 422 via Pydantic. Uploads above `MAX_UPLOAD_SIZE_MB` are rejected.

Uploaded source files are persisted under `documents/` so they can be re-indexed
through the API; reindex deletes old chunks first, so a shorter new version leaves
no stale chunks.

---

## Configuration

All runtime config lives in `.env` (copied from `.env.example`). Every option and
its default is documented in that file. No secrets are hardcoded in source.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `ollama` command not found | Install from https://ollama.com and reopen the terminal. |
| Connection refused on `http://localhost:11434` | Start the daemon: `ollama serve`. |
| `model not found` | Run `ollama pull <model>` (see commands above). |
| PowerShell activation script blocked | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`. |
| `chromadb` / native package fails to install on Python 3.14 | Use Python 3.12 or 3.13 instead (see Prerequisites). |

---

## RAG concept glossary (short)

- **Embedding** — a vector of numbers representing the meaning of text. Similar meanings → nearby vectors.
- **Vector search** — find the stored vectors closest to the question vector.
- **Chunking** — split long documents into smaller pieces so retrieval is precise.
- **Top-K** — how many of the closest chunks we retrieve (default 3).
- **Similarity threshold** — the minimum relevance a chunk must have to be used as context.
- **Hallucination** — the model inventing answers it can't justify from context; RAG reduces this by grounding answers in retrieved chunks.
- **Prompt augmentation** — inserting retrieved chunks into the prompt as context.

A full learning guide — explaining RAG, embeddings, vector search, chunking,
Top-K, similarity, prompt augmentation, hallucination, and the difference
between an LLM and an embedding model, all tied to this project's code — is in
[`docs/LEARNING_GUIDE.md`](docs/LEARNING_GUIDE.md).
