# RAGVault

[![CI](https://github.com/Jewaira/RAGVault/actions/workflows/ci.yml/badge.svg)](https://github.com/Jewaira/RAGVault/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11-blue)
![LLM](https://img.shields.io/badge/LLM-AWS%20Bedrock-orange)

**Upload a PDF, ask questions about it, and get answers that cite the page they came from, with every conversation saved in PostgreSQL.**

<!-- DEMO: record an upload and two questions, save as docs/demo.gif -->
![Demo](docs/demo.gif)

---

## How it works

```mermaid
flowchart LR
    U[POST /upload_pdf] --> V{Valid PDF?}
    V -->|no| E[400 error]
    V -->|yes| S[Save as document_id.pdf]
    S --> X[Split into chunks<br/>tag document_id + page]
    X --> EM[Titan embeddings]
    EM --> C[(Chroma)]
    S --> P[(PostgreSQL<br/>session → document)]

    Q[POST /chat] --> L[Look up the session's document]
    P --> L
    L --> R[Search only that document's chunks]
    C --> R
    R --> A[Claude on Bedrock<br/>answers with citations]
    A --> H[(Save Q&A to PostgreSQL)]
    A --> O[Answer + sources]
```

- **Each upload is its own document.** Chunks carry a `document_id`, and each chat session is tied to one document, so two users (or two PDFs) never see each other's content.
- **Answers cite their sources.** Retrieved chunks are numbered, the model cites them as `[1]`, `[2]`, and the API returns the file name and page for each.
- **It says when it doesn't know.** If the document doesn't contain the answer, it says so instead of guessing.
- **Uploads are checked.** Only real PDFs (checked by content, not just the name) under 20 MB are accepted, and files are saved under a generated name, never the user's.

## Run it in 3 commands

Requires Docker and AWS credentials with access to Amazon Bedrock.

```bash
git clone https://github.com/Jewaira/RAGVault.git && cd RAGVault
cp .env.sample .env        # add your AWS keys
docker compose up --build  # API on http://localhost:8000/docs
```

Without Docker: start PostgreSQL, fill in `.env`, then `pip install -r requirements.txt` and `python main.py`.

## API

| Method | Endpoint | What it does |
| --- | --- | --- |
| POST | `/upload_pdf` | Upload a PDF; returns `document_id` and a `session_id` |
| POST | `/chat` | `{"question", "session_id", "new_session"}` → answer + sources |
| GET | `/get_session?session_id=` | Full chat history for a session |
| GET | `/health` | Health check |

Example:

```bash
curl -F "file=@report.pdf" localhost:8000/upload_pdf
# {"document_id": "…", "session_id": "3f2a…", "chunks": 42, "status": "ready"}

curl -X POST localhost:8000/chat -H "Content-Type: application/json" \
  -d '{"question": "What are the main findings?", "session_id": "3f2a…"}'
# {"answer": "The report finds … [1][3]", "sources": [{"ref": 1, "filename": "report.pdf", "page": 4, …}]}
```

## Database schema

```
chat_sessions                        chat_messages
─────────────────────────────        ──────────────────────────────────
session_id  (PK) UUID    ◄────────── session_id  (FK) UUID
history_name     TEXT                message_id  (PK) UUID
document_id      TEXT                question         TEXT
created_at       TIMESTAMPTZ         answer           TEXT
                                     timestamp        TIMESTAMPTZ
```

## Tests

```bash
pip install -r requirements.txt pytest httpx
pytest -q
```

The tests cover upload validation, safe file names, keeping documents separate (including a real Chroma store), citations in the prompt, and session handling. They don't call AWS, so they run in CI without credentials.

## Project layout

```
app.py          FastAPI app and startup
rag.py          indexing, retrieval and answering
routes/pdf.py   POST /upload_pdf
routes/chat.py  POST /chat, GET /get_session
db/             PostgreSQL connection, schema and queries
tests/          unit and integration tests
```

## Tech stack

FastAPI · LangChain · AWS Bedrock (Claude Haiku, Titan embeddings) · Chroma · PostgreSQL (asyncpg) · Docker Compose · pytest · GitHub Actions

## Roadmap

- [ ] Hybrid search (BM25 + vectors) and a reranker
- [ ] Evaluation harness with RAGAS scores in CI
- [ ] Several PDFs per session
- [ ] Arabic and Hindi documents
