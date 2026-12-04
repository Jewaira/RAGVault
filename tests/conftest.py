import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from routes import chat as chat_routes
from routes import pdf as pdf_routes


class FakeDB:
    """In-memory stand-in for the PostgreSQL helpers."""

    def __init__(self):
        self.sessions = {}   # session_id -> document_id
        self.messages = []

    async def create_session(self, pool, history_name, document_id):
        import uuid

        session_id = str(uuid.uuid4())
        self.sessions[session_id] = document_id
        return session_id

    async def get_session_document(self, pool, session_id):
        return self.sessions.get(session_id)

    async def store_chat_history(self, pool, session_id, question, answer):
        self.messages.append((session_id, question, answer))
        return f"msg-{len(self.messages)}"


@pytest.fixture
def fake_db(monkeypatch):
    db = FakeDB()
    monkeypatch.setattr(pdf_routes, "create_session", db.create_session)
    monkeypatch.setattr(chat_routes, "create_session", db.create_session)
    monkeypatch.setattr(chat_routes, "get_session_document", db.get_session_document)
    monkeypatch.setattr(chat_routes, "store_chat_history", db.store_chat_history)
    return db


@pytest.fixture
def indexed(monkeypatch):
    """Record what gets indexed instead of calling Bedrock."""
    calls = []

    def fake_index(file_path, document_id, filename):
        calls.append({"path": file_path, "document_id": document_id, "filename": filename})
        return 3

    monkeypatch.setattr(pdf_routes, "index_document", fake_index)
    return calls


@pytest.fixture
def answered(monkeypatch):
    """Record which document each question searched."""
    calls = []

    async def fake_answer(question, document_id):
        calls.append(document_id)
        return {"answer": f"answer from {document_id}", "sources": [{"ref": 1, "page": 2}]}

    monkeypatch.setattr(chat_routes, "answer_question", fake_answer)
    return calls


@pytest.fixture
def client(tmp_path, monkeypatch, fake_db, indexed, answered):
    monkeypatch.setattr(pdf_routes, "UPLOAD_DIR", str(tmp_path / "uploads"))
    app = FastAPI()
    app.include_router(pdf_routes.router)
    app.include_router(chat_routes.router)
    app.state.pool = None
    return TestClient(app)


PDF_BYTES = b"%PDF-1.4\n% test file\n"
