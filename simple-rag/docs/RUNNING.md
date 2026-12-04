# Running the Simple Local RAG app

How to start the application and ask questions through the REST API. Tested on
**Windows PowerShell**. You need **two** terminals while running.

> The app runs fully locally — [Ollama](https://ollama.com) for the LLM
> (`qwen3:1.7b`) and embeddings (`bge-m3`), and ChromaDB for storage. No cloud
> APIs.

---

## Prerequisites (one-time)

1. Install Ollama from https://ollama.com.
2. Pull the models (≈2.5 GB total):
   ```powershell
   ollama pull qwen3:1.7b
   ollama pull bge-m3
   ```
3. Install Python dependencies (in the project's virtual environment):
   ```powershell
   cd D:\ai\lms_rag
   .\simple-rag\.venv\Scripts\python.exe -m pip install -r simple-rag\requirements.txt
   ```
4. Create your local `.env` (defaults are fine to start):
   ```powershell
   Copy-Item simple-rag\.env.example simple-rag\.env
   ```
5. (Optional) Ingest the sample documents so you have something to query:
   ```powershell
   cd D:\ai\lms_rag\simple-rag
   .\.venv\Scripts\python.exe run.py ingest
   ```

> If PowerShell blocks the activation script: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

---

## Step 1 — Terminal 1: keep Ollama running

```powershell
ollama serve
```

Leave this terminal open. Verify the models are present with `ollama list` —
you should see `qwen3:1.7b` and `bge-m3`.

---

## Step 2 — Terminal 2: start the API server

From the workspace root:

```powershell
cd D:\ai\lms_rag
.\simple-rag\.venv\Scripts\uvicorn.exe app.main:app --reload --app-dir simple-rag
```

The API now runs on **http://127.0.0.1:8000**. Leave this terminal open.

---

## Step 3 — ask a question

### Option A: Swagger UI (easiest, no typing commands)

Open **http://127.0.0.1:8000/docs** in your browser.

1. Find `POST /api/chat/ask`.
2. Click **Try it out**.
3. Edit the request body:
   ```json
   {
     "question": "Can parents approve homework?",
     "top_k": 3
   }
   ```
4. Click **Execute**.

### Option B: PowerShell command (Terminal 3)

```powershell
$body = @{ question = "Can parents approve homework?"; top_k = 3 } | ConvertTo-Json
$resp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/chat/ask" -Method Post -ContentType "application/json" -Body $body
$resp.answer
$resp.sources
```

### Response format

```json
{
  "answer": "Yes, parents can approve homework...",
  "sources": [
    {
      "document_name": "student_guide.txt",
      "chunk_id": "student_guide_000",
      "content": "Parents can review submitted homework...",
      "relevance_score": 0.6
    }
  ],
  "retrieved_chunks": 2,
  "elapsed_ms": 5741.5
}
```

- `sources` lists the chunks used as context, with a cosine **relevance score**
  in `[0, 1]` (`similarity = 1 − distance`; higher is more relevant).
- If the knowledge base has nothing relevant, the answer says
  *"I do not have enough information…"* and `sources` is empty.

---

## Other endpoints

### Health check (Ollama + models + vector DB status)

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/api/health"
```

### List ingested documents

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/api/documents"
```

### Upload a new document (txt / md / pdf / docx)

```powershell
curl.exe -F "file=@D:\ai\lms_rag\simple-rag\sample_documents\teacher_guide.txt" `
  http://127.0.0.1:8000/api/documents/upload
```

Returns the ingestion status and chunk count.

### Re-index a document (re-ingest the stored source file)

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/documents/teacher_guide/reindex" -Method Post
```

> Reindex is only available for documents uploaded through the API (their source
> file is saved under `documents/`). It deletes old chunks first, so a shorter
> new version leaves no stale chunks.

### Delete a document

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/documents/teacher_guide" -Method Delete
```

---

## Endpoint reference

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | App + Ollama + models + vector DB status |
| `POST` | `/api/documents/upload` | Upload + ingest a file (multipart `file`) |
| `GET` | `/api/documents` | List ingested documents |
| `GET` | `/api/documents/{document_id}` | Get one document's summary |
| `DELETE` | `/api/documents/{document_id}` | Delete a document's chunks |
| `POST` | `/api/documents/{document_id}/reindex` | Re-ingest the stored source file |
| `POST` | `/api/chat/ask` | Ask a question (body: `{question, top_k?}`) |

Full, interactive docs are always at **http://127.0.0.1:8000/docs**.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `Connection refused` on port 8000 | The uvicorn server isn't running — start it (Step 2). |
| Health says Ollama `unreachable` | Run `ollama serve` in another terminal (Step 1). |
| Health says `missing: bge-m3` / `qwen3` | Run `ollama pull <model>`. |
| `404` on `/api/documents/{id}/reindex` | That document wasn't uploaded via the API (no stored source file). Re-upload it, or re-ingest via the CLI: `python run.py ingest path\to\file`. |
| A question takes several seconds | That's `qwen3:1.7b` generating the answer, not a hang. |
| Empty `sources` / "not enough information" | The knowledge base is empty or has no relevant chunk. Ingest documents, or lower `SIMILARITY_THRESHOLD` in `.env`. |
| Answers are off-topic | Try a higher `top_k` or lower `SIMILARITY_THRESHOLD`. |

---

## CLI alternative

You can also use the command-line interface instead of the HTTP API:

```powershell
cd D:\ai\lms_rag\simple-rag
.\.venv\Scripts\python.exe run.py ingest            # ingest sample documents
.\.venv\Scripts\python.exe run.py ask "How can students join a class?"
.\.venv\Scripts\python.exe run.py chat              # interactive loop
.\.venv\Scripts\python.exe run.py list
.\.venv\Scripts\python.exe run.py delete student_guide
```
