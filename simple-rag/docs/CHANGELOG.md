# Changelog — Simple Local RAG

A running log of every session: what was completed, what changed, what broke,
and how it was fixed. Add a new entry at the **top** each session.

| Tag | Meaning |
|---|---|
| ✅ DONE | Feature or phase completed and verified |
| 🔧 CHANGED | Refactor, config tweak, structural change |
| 🐛 BUG | Bug found — describe symptoms |
| 🔨 FIX | Bug fixed — reference the BUG entry |
| ⚠️ NOTE | Decision, observation, or thing to revisit |

---

## 2026-12-04 — Session 2

### ✅ DONE — React web UI created (`rag-web/`)
New Vite + React + TypeScript project at `D:\ai\lms_rag\rag-web\`.

Stack: React 18, TypeScript, Tailwind CSS v4 (Vite plugin), Axios, Lucide icons.

Features built:
- **ChatPanel** — sends questions to `POST /api/chat/ask`, shows answers with
  collapsible source cards (document name, chunk ID, relevance % bar, full content)
- **DocumentPanel** — upload (txt/md/pdf/docx), list, delete, reindex via the
  document API; inline error messages
- **HealthBadge** — polls `GET /api/health` on load; click to refresh; tooltip
  shows per-component detail
- **Suggested questions** — five sample LMS questions shown when chat is empty
- **Top-K selector** — dropdown (1–5) in the input bar, sent with each request
- **Responsive layout** — sidebar + chat side-by-side on md+; tab switcher on mobile

Vite dev server proxies `/api → http://127.0.0.1:8000` so no hardcoded URLs.

Build verified: `npm run build` exits 0, 295 kB JS bundle.

### 🔧 CHANGED — CORS added to FastAPI (`app/main.py`)
Added `CORSMiddleware` allowing origins `http://localhost:5173` and
`http://127.0.0.1:5173` (the Vite dev server). Without this the browser blocks
all API responses.

---

## 2026-12-04 — Session 1

### ✅ DONE — Phase 3: FastAPI REST API complete
All seven endpoints working and manually verified:
- `GET /api/health`
- `POST /api/documents/upload`
- `GET /api/documents`
- `GET /api/documents/{id}`
- `DELETE /api/documents/{id}`
- `POST /api/documents/{id}/reindex`
- `POST /api/chat/ask`

### ✅ DONE — Phase 2: Core RAG pipeline + CLI complete
Full pipeline working end-to-end from the command line:
- Document loader (TXT, MD, PDF, DOCX)
- Text splitter — 500-char sliding window, 100-char overlap, stable chunk IDs
- Embedding service — `bge-m3` via Ollama, 1024-dim vectors, batch support
- Vector store — ChromaDB persistent, cosine space, upsert (idempotent)
- Ingestion service — loader → splitter → embed → store
- RAG service — embed question → retrieve → threshold → prompt → `qwen3:1.7b`
- CLI (`run.py`) — `ingest`, `ask`, `chat`, `list`, `delete`

Verified all five sample questions including out-of-domain "pay school fees"
returning "I do not have enough information" safely.

### ✅ DONE — Phase 1: Environment and project foundation complete
- Project structure created under `simple-rag/`
- Python venv at `simple-rag/.venv`
- Dependencies installed (`requirements.txt`)
- Ollama running with `qwen3:1.7b` and `bge-m3` pulled
- Sample documents created (`student_guide.txt`, `teacher_guide.txt`)
- `.env.example` and `.gitignore` in place
