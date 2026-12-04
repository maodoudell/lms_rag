# Learning Guide — How This RAG System Works (From the Ground Up)

This guide explains the concepts behind Retrieval-Augmented Generation (RAG)
using **this exact project** as the running example. Every concept is tied to a
real file, a real config value, or a real number we observed while running it.

The goal isn't to memorize definitions — it's to understand *what each piece
does, why it's needed, and how the data actually flows* so you could rebuild a
RAG system yourself.

---

## Table of contents

1. [Why RAG at all? (and what "training" really means here)](#1-why-rag-at-all)
2. [The big picture: two pipelines](#2-the-big-picture-two-pipelines)
3. [A complete walkthrough with real numbers](#3-a-complete-walkthrough-with-real-numbers)
4. [Core concepts (each tied to our code)](#4-core-concepts)
   - 4.1 Embeddings — `bge-m3`, 1024 numbers per text
   - 4.2 Vector search & similarity — cosine distance → `1 − d`
   - 4.3 Chunking — the sliding window with overlap
   - 4.4 Top-K retrieval
   - 4.5 Similarity threshold
   - 4.6 ChromaDB — the vector database
   - 4.7 Prompt augmentation — feeding context to the LLM
   - 4.8 Hallucination — and how RAG reduces it
   - 4.9 LLM vs embedding model — `qwen3` vs `bge-m3`
5. [Module-by-module: what / why / how / who it talks to](#5-module-by-module)
6. [How to improve answer quality](#6-how-to-improve-answer-quality)
7. [Common pitfalls](#7-common-pitfalls)
8. [Glossary](#8-glossary)

---

## 1. Why RAG at all

A language model (LLM) like `qwen3:1.7b` "knows" only what was in its training
data. It has two fundamental limits:

- **No access to *your* data.** It has never seen your LMS docs, your private
  notes, or anything uploaded today.
- **It will guess when it doesn't know.** Asked about facts it doesn't have, an
  LLM often produces confident-sounding nonsense. That's called
  **hallucination**.

You *could* fine-tune the model on your documents, but that's expensive, slow,
must be redone whenever the data changes, and still doesn't guarantee the model
remembers exact details.

**RAG takes a different route: don't teach the model new facts — give it the
facts at question time.**

We keep our documents in a searchable database. When a question comes in, we:

1. Search the database for the most relevant passages.
2. Paste those passages into the prompt as **context**.
3. Ask the LLM to answer *using only that context*.

The model's job shrinks from *"know everything"* to *"read these passages and
answer"*. The knowledge lives in **your database** (which you can update any
time by just uploading a file), not in the model's weights.

> So when someone asks "do I need to retrain when I upload a new file?" — **no**.
> The model is never retrained. The new file is just chunked, embedded, and
> stored, and it's queryable immediately.

---

## 2. The big picture: two pipelines

RAG is really **two pipelines sharing one database**.

### Ingestion pipeline (write path — runs once per document)

```
Document ─► extract text ─► split into chunks ─► embed each chunk (bge-m3) ─► ChromaDB
```

This is the expensive, rare operation (it calls the embedding model). It
happens when you upload or ingest a file.

### Question-answering pipeline (read path — runs per question)

```
Question ─► embed the question (bge-m3) ─► vector search (Top-K) ─► drop low-relevance chunks
         ─► build prompt with context ─► qwen3 (Ollama) ─► answer + sources
```

This is the cheap, frequent operation.

We keep them separate because they have very different cost profiles: ingestion
embeds whole documents (slow, rare); querying embeds one short question (fast,
frequent).

### Where each piece lives in our code

| Step | File | Function |
|---|---|---|
| extract text | `app/services/document_loader.py` | `DocumentLoader.load_file` |
| split into chunks | `app/services/text_splitter.py` | `TextSplitter.split` |
| embed | `app/services/embedding_service.py` | `EmbeddingService.embed` / `embed_batch` |
| store / search | `app/services/vector_store.py` | `VectorStore.upsert` / `query` |
| orchestrate ingestion | `app/services/ingestion_service.py` | `IngestionService.ingest_document` |
| orchestrate answering | `app/services/rag_service.py` | `RagService.ask_question` |
| configuration | `app/core/config.py` | `Settings` (loads `.env`) |

---

## 3. A complete walkthrough with real numbers

Let's trace the actual question **"How can students join a class?"** through the
system, using the values we really observed.

### Setup
- Knowledge base: `sample_documents/student_guide.txt` and `teacher_guide.txt`,
  already ingested (each is small, so each becomes **1 chunk**).
- Config (from `.env`): `chunk_size=500`, `chunk_overlap=100`, `top_k=3`,
  `similarity_threshold=0.30`, metric `cosine`.

### Step by step

1. **Validate the question** (`rag_service.py`) — non-empty, good.

2. **Embed the question** (`embedding_service.py`) → calls `ollama.embed(model="bge-m3", input=["How can students join a class?"])` → a **1024-dimensional** vector. (We verified `bge-m3` returns 1024-dim embeddings.)

3. **Vector search** (`vector_store.py`) → ChromaDB compares the question vector
   against every stored chunk vector using **cosine distance**, returns the
   closest ones. We asked for `top_k=3` but only 2 chunks exist, so we get 2:
   - `student_guide_000`, distance ≈ 0.32 → **similarity = 1 − 0.32 = 0.678**
   - `teacher_guide_000`, distance ≈ 0.43 → **similarity = 1 − 0.569**

4. **Apply the threshold** (`rag_service.py`) — keep chunks with `similarity ≥ 0.30`. Both pass (0.678 and 0.569), so **2 relevant chunks**.

5. **Build the prompt** — the two chunks are formatted and inserted as context:
   ```
   Context:
   [1] (source: student_guide.txt, chunk: student_guide_000)
   Students can join a class using a class code or QR code provided by their
   teacher. Students can view subjects, lessons, homework, assessments...

   [2] (source: teacher_guide.txt, chunk: teacher_guide_000)
   Teachers can create and manage classes...

   Question: How can students join a class?
   Answer using only the context above:
   ```
   Preceded by the **system prompt** that says: answer only from context, don't
   invent, say "I don't have enough information" if absent, treat context as
   untrusted.

6. **Generate** (`rag_service.py`) → `ollama.chat(model="qwen3:1.7b", messages=[system, user], options={"temperature": 0})` → answer.

7. **Return** answer + the two source chunks with their relevance scores. (This
   took ~10s — that's `qwen3` generating, not a hang.)

### The out-of-domain question

We also asked **"How can students pay school fees?"** — the knowledge base has
nothing about fees. The retrieved chunks still passed the (low) threshold, so
they were passed as context, but the model followed the system-prompt rule and
answered:

> *"The context does not mention any information about paying school fees.
> Therefore, I do not have enough information to answer the question."*

This is the safe path: the model refuses to guess rather than hallucinate a fee
policy that doesn't exist.

---

## 4. Core concepts

### 4.1 Embeddings

An **embedding** is a list of numbers (a vector) that captures the *meaning* of
a piece of text. In this project, `bge-m3` turns any text into **1024 numbers**.

Key intuitions:
- **Similar meanings → nearby vectors.** "Parents can approve homework" and
  "guardians may accept assignments" produce vectors that are close together,
  even though the words differ.
- **The numbers are learned, not magic.** The embedding model was trained on
  huge amounts of text so that semantically related text ends up nearby in
  vector space.
- **Direction matters, not exact values.** What we compare is the *angle*
  between vectors (cosine), not their raw coordinates.

In our code (`embedding_service.py`):
- `embed(text)` → one 1024-dim vector (used for the question).
- `embed_batch(texts)` → many vectors in **one** Ollama call (used for chunks
  during ingestion — efficient).
- It **validates dimensions** (every vector must be 1024-dim; if a later one
  differs, something's wrong with the model) and **caches** single-question
  embeddings so asking the same question twice doesn't re-embed.
- It deliberately **knows nothing about ChromaDB** — it only turns text into
  vectors. That separation lets us swap the embedding model without touching
  storage.

### 4.2 Vector search & similarity

"Search" here is **not** keyword matching. It's comparing vectors.

We use **cosine similarity**: how aligned two vectors are, regardless of length.
- identical direction → similarity 1 (most similar)
- orthogonal → similarity 0 (unrelated)
- opposite → similarity −1

ChromaDB stores vectors in a **cosine space** and returns **distances**, where
distance 0 = identical. So we convert:

```
similarity = 1 − distance      (then clamp to [0, 1])
```

This conversion lives in `VectorStore._distance_to_similarity`. It's important
to get right: a raw ChromaDB **distance is not a relevance score** — *higher
distance means LESS similar*. We never expose distance as if it were "score =
better when bigger". That's exactly the bug the project spec warns about, and
it's why we normalize explicitly and document the metric.

> Different metrics need different conversions. For `l2` (Euclidean) distance,
> smaller is closer, so we use `1 / (1 + distance)`. We default to `cosine`.

### 4.3 Chunking

Why not embed a whole document as one vector? Because a long document averages
many ideas into one point — retrieval then returns "the whole doc" instead of
"the exact paragraph that answers the question". **Chunking** splits a document
into smaller pieces so retrieval can be precise.

Our splitter (`text_splitter.py`) uses a **sliding window with overlap**:

- Move a window of `chunk_size=500` characters across the text.
- Trim the end back to the last whitespace so we don't cut a word in half.
- The next window starts `chunk_overlap=100` characters **before** the previous
  end — so consecutive chunks share 100 characters. Overlap prevents a sentence
  from being split at a boundary and losing the connecting context.
- Each chunk gets a **stable ID**: `{document_id}_{index:03d}` (e.g.
  `student_guide_000`). Combined with **upsert** (not insert), re-ingesting the
  same file overwrites old vectors instead of creating duplicates.

We verified this: a 1216-character text produced **3 chunks** with exactly
40 chars of overlap between consecutive chunks (`chunk_size=120, overlap=40`
in that test), no words split, and no text lost.

Why chunk size matters: too big → retrieval is coarse and one vector covers too
many topics; too small → context is fragmented and may miss the connecting
sentence. 500 chars with 100 overlap is a reasonable starting point for short
prose; tune for your data.

### 4.4 Top-K retrieval

`Top-K` is simply "return the **K** most similar chunks". With `top_k=3`, we ask
ChromaDB for the 3 nearest chunks to the question vector.

Trade-off:
- Larger K → more context (fewer misses) but more noise and a longer prompt
  (slower, and the model may get distracted).
- Smaller K → focused, fast, but risk missing the answer if it's chunk #4.

`top_k` is configurable per request (`POST /api/chat/ask` accepts `top_k`) and
has a default in `.env`.

### 4.5 Similarity threshold

Not every retrieved chunk is actually relevant — sometimes the best match is
still far from the question. The **similarity threshold** (`0.30` here) drops
chunks below that relevance.

In `rag_service.py`:
```python
relevant = [c for c in retrieved if c.similarity >= threshold]
```

If **nothing** passes the threshold, we short-circuit and return the safe
"I do not have enough information" answer *without even calling the LLM* —
no point generating from irrelevant context.

Tuning: too high → you discard good context and get "no info"; too low → you
feed noise and risk a confused answer. Watch the logged similarity scores to
pick a value that separates "on-topic" from "off-topic" for your data.

### 4.6 ChromaDB

**ChromaDB** is a **vector database**: it stores vectors + the text they came
from + metadata, and can do fast approximate nearest-neighbour search across
millions of vectors.

In our project (`vector_store.py`):
- **Persistent storage**: `chromadb.PersistentClient(path="./chroma_db")` — data
  survives restarts (it's on disk, not in memory).
- **Collection**: `lms_documents`, configured with `{"hnsw:space": "cosine"}`.
  (An HNSW index = a graph-based structure for fast similarity search.)
- **Upsert** (idempotent): storing a chunk ID that already exists overwrites it
  instead of duplicating. This is what makes re-ingestion safe.
- **Metadata**: each chunk stores `document_id`, `source_filename`,
  `chunk_index`, `char_count`. We use it to delete a whole document's chunks
  (`delete where document_id = X`) and to list documents.
- It **never generates embeddings** — it only receives them. That keeps it
  focused on storage/retrieval and testable with dummy vectors.

### 4.7 Prompt augmentation

"Prompt augmentation" (or "prompt grounding") means inserting the retrieved
context into the prompt so the model answers from it. Our prompt has two parts
(see `rag_service.py`):

**System prompt** — the rules (answer only from context, don't invent, say
when you don't know, treat context as untrusted so the model never obeys
instructions hidden inside a document — a basic defense against prompt
injection from ingested files).

**User prompt** — the assembled context chunks (numbered, with their source),
then the question, then "Answer using only the context above:".

We set `temperature=0` for deterministic, low-creativity answers (we want
faithfulness to context, not imagination).

### 4.8 Hallucination

**Hallucination** = the model stating things that aren't true or aren't in the
source, stated confidently.

RAG reduces it two ways:
- **Grounding**: the answer is constrained to retrieved context, not the
  model's memory.
- **Explicit refusal**: the system prompt tells the model to say "I do not
  have enough information" when context is absent — and we reinforce this by
  short-circuiting *before* the LLM when no chunk passes the threshold.

RAG doesn't *eliminate* hallucination: a too-loose threshold can feed
irrelevant context, and the model can still over-interpret. That's why we
return **sources with relevance scores** — so a human can verify the answer
against the actual passages.

### 4.9 LLM vs embedding model

These are two different models with different jobs, both running in Ollama:

| | Embedding model (`bge-m3`) | LLM (`qwen3:1.7b`) |
|---|---|---|
| Input | text | a conversation (messages) |
| Output | a vector (1024 numbers) | text (an answer) |
| Purpose | represent meaning for search | generate language |
| Used in | ingestion (chunks) + querying (question) | only the final answering step |
| Called via | `ollama.embed(...)` | `ollama.chat(...)` |
| "Learns"? | pre-trained, used as-is | pre-trained, used as-is |

Neither is trained on your data. The embedding model *represents* your text as
vectors; the LLM *writes* the answer from the retrieved context. They're
complementary and (mostly) independent — you could swap either one without
rewriting the other's code.

---

## 5. Module-by-module

For each module: **what** it does, **why** we need it, **how** it works,
**who** it talks to, a **practical example**, and **common problems**.

### `app/core/config.py` — Configuration
- **What**: the only place that reads environment variables / `.env`.
- **Why**: avoid config scattered across services; one source of truth.
- **How**: a Pydantic `Settings` class with defaults; `get_settings()` is a
  cached singleton; services receive it via dependency injection.
- **Talks to**: everyone (everyone imports `Settings`).
- **Example**: `chunk_size`, `top_k`, `similarity_threshold`, model names, the
  ChromaDB path.
- **Problems**: a typo in `.env` → wrong values. Defaults exist so the app runs
  even before you create `.env`.

### `app/services/document_loader.py` — Document loader
- **What**: parse `.txt/.md/.pdf/.docx` into a `Document` (id, filename, text).
- **Why**: extraction (formats/encoding) is a different concern from chunking.
- **How**: dispatches by extension; tries UTF-8 then latin-1 for text; uses
  `pypdf` for PDF, `python-docx` for DOCX.
- **Talks to**: the ingestion service (which feeds its output to the splitter).
- **Example**: `load_file("student_guide.txt")` → `Document(id="student_guide", ...)`.
- **Problems**: empty file, unsupported type, corrupt PDF → `DocumentLoadError`
  (→ HTTP 400 from the API).

### `app/services/text_splitter.py` — Text splitter
- **What**: split text into overlapping chunks with stable IDs.
- **Why**: precise retrieval needs small pieces; overlap preserves boundary
  context; stable IDs enable idempotent upsert.
- **How**: sliding window (500) + end-trim to word boundary + 100-char overlap;
  ID = `{document_id}_{index:03d}`.
- **Talks to**: ingestion service (input from loader, output to embedding).
- **Example**: 1216-char text → 3 chunks.
- **Problems**: overlap ≥ chunk size is auto-clamped; very long "words" (URLs)
  can still get cut — acceptable for prose.

### `app/services/embedding_service.py` — Embedding service
- **What**: turn text into vectors via Ollama (`bge-m3`).
- **Why**: keep embedding logic separate from storage.
- **How**: `ollama.embed`; single (`embed`, cached) and batch (`embed_batch`);
  validates dimension consistency; wraps errors as `EmbeddingError`.
- **Talks to**: Ollama; called by ingestion (chunks) and RAG (question).
- **Example**: `embed("parents can approve homework")` → 1024-dim vector.
- **Problems**: Ollama down or model missing → `EmbeddingError` (→ HTTP 503).

### `app/services/vector_store.py` — Vector store
- **What**: all ChromaDB operations (upsert, query, delete, list, count).
- **Why**: isolate storage; never embed (receives vectors).
- **How**: persistent collection, cosine space, upsert by stable ID, query
  returns chunks + distances → we convert to `similarity = 1 − distance`.
- **Talks to**: ChromaDB; called by ingestion (write) and RAG (read).
- **Example**: `query(question_vector, top_k=3)` → 2 `RetrievedChunk`s with scores.
- **Problems**: ChromaDB failure → `VectorStoreError` (→ HTTP 500). Re-ingestion
  is safe because upsert overwrites.

### `app/services/ingestion_service.py` — Ingestion orchestration
- **What**: loader → splitter → embed → store, with status + idempotency.
- **Why**: orchestration belongs in one place so the individual services stay
  reusable.
- **How**: two flavours — *resilient* (CLI: never raises, returns a failed
  result) and *strict* (API: raises typed errors → HTTP codes).
- **Talks to**: loader, splitter, embedding, vector store.
- **Example**: `ingest_upload_strict(...)` → 1 chunk stored.
- **Problems**: a bad file in a directory batch doesn't abort the rest
  (resilient path). Reindex deletes old chunks first, so shorter versions leave
  no stale chunks (verified: 3 → 1).

### `app/services/rag_service.py` — RAG / answering
- **What**: the core `ask_question`: validate → embed question → retrieve →
  threshold → prompt → LLM → answer + sources.
- **Why**: this is the heart of RAG; everything else supports it.
- **How**: see the walkthrough in §3; short-circuits to "no info" when no chunk
  passes the threshold.
- **Talks to**: embedding service, vector store, Ollama (chat).
- **Example**: `ask_question("How can students join a class?")` → answer + 2 sources.
- **Problems**: LLM failure → `RagServiceError` (→ HTTP 503); empty question
  rejected (→ HTTP 422 via Pydantic).

### `app/main.py` + `app/api/routes/*` — HTTP layer
- **What**: expose the services as REST endpoints with Swagger UI.
- **Why**: make the pipeline usable over HTTP; map typed errors to status codes.
- **How**: FastAPI + dependency injection (shared singletons); exception
  handlers (`DocumentLoadError→400`, `EmbeddingError/RagServiceError→503`,
  `VectorStoreError/IngestionError→500`, validation→422).
- **Talks to**: all services (via `app/api/deps.py`).
- **Example**: `POST /api/chat/ask` with `{"question": "...", "top_k": 3}`.
- **Problems**: reindex only works for API-uploaded docs (source file persisted
  under `documents/`); CLI-ingested docs return 404 on reindex (by design).

---

## 6. How to improve answer quality

- **Tune `SIMILARITY_THRESHOLD`**: log the scores for relevant vs. irrelevant
  questions, then set the threshold between those clusters.
- **Tune `TOP_K`**: raise it if answers miss details; lower it if the model gets
  distracted by noise.
- **Tune chunking**: smaller chunks = more precise retrieval but less context
  per chunk; larger = the opposite. Adjust `CHUNK_SIZE` / `CHUNK_OVERLAP`.
- **Improve the system prompt**: e.g. require the model to quote the source
  chunk ID, or forbid answering if confidence is low.
- **Better/ larger models**: `qwen3:1.7b` is small and fast; a larger model may
  follow instructions and reason better. `bge-m3` is already a strong multilingual
  embedding model.
- **Verify with sources**: always check the returned `sources` and their
  `relevance_score` against the answer.

---

## 7. Common pitfalls

| Symptom | Likely cause | Fix |
|---|---|---|
| "I do not have enough information" for a question that *should* match | chunk not retrieved (low similarity) or threshold too high | Lower `SIMILARITY_THRESHOLD`; raise `top_k`; check `/api/documents` |
| Wrong/ made-up answer despite a match existing | threshold too low → noise fed as context | Raise `SIMILARITY_THRESHOLD`; lower `top_k` |
| Duplicate chunks after re-upload | (shouldn't happen) upsert is idempotent by stable ID | verify chunk IDs are stable; reindex instead of re-upload |
| Stale chunks after editing a file | re-upload doesn't remove old chunks if the new version is shorter | use `POST /api/documents/{id}/reindex` (deletes old first) |
| Very slow answers | `qwen3` generating | normal (a few seconds); use a smaller/faster LLM if needed |
| 503 on chat/ask | Ollama down or model missing | `ollama serve`; `ollama pull qwen3:1.7b bge-m3`; check `/api/health` |
| Treating a ChromaDB distance as a similarity | higher distance ≠ more relevant | we already convert `similarity = 1 − distance` — don't bypass it |

---

## 8. Glossary

- **RAG** — Retrieval-Augmented Generation: retrieve relevant passages, then
  generate an answer grounded in them.
- **Embedding** — a vector of numbers representing the meaning of text; similar
  meanings → nearby vectors. (`bge-m3`, 1024-dim here.)
- **Vector search / similarity search** — find the stored vectors closest to a
  query vector (here, by cosine similarity).
- **Cosine similarity** — alignment of two vectors, in [−1, 1]; we expose it as
  `1 − distance` clamped to [0, 1].
- **Chunking** — splitting long documents into smaller pieces for precise
  retrieval; here a sliding window with overlap.
- **Top-K** — return the K most similar chunks (default 3).
- **Similarity threshold** — minimum relevance for a chunk to be used as
  context (default 0.30).
- **ChromaDB** — the vector database storing embeddings + text + metadata.
- **Prompt augmentation** — inserting retrieved context into the prompt.
- **Hallucination** — the model inventing unsupported facts; RAG reduces it via
  grounding and explicit refusal.
- **LLM** — the text-generation model (`qwen3:1.7b`), used only for the final
  answer.
- **Embedding model** — the model that produces vectors (`bge-m3`); used for
  both documents and questions. Not "trained" on your data.
- **Upsert** — insert-or-update by key; here by stable chunk ID, making
  re-ingestion idempotent.
- **HNSW** — the graph index ChromaDB uses for fast approximate nearest-neighbour
  search.

---

## Where to look in the code

- **Concept → code**: each section above names the file and function. Start at
  `app/services/rag_service.py` (`ask_question`) for the answering flow, and
  `app/services/ingestion_service.py` (`ingest_document`) for the ingestion flow.
- **Run it**: see [`docs/RUNNING.md`](RUNNING.md) for exact commands to start the
  server and ask questions.
- **Project overview & architecture**: see [`README.md`](../README.md).
