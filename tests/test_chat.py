import uuid

from tests.conftest import PDF_BYTES


def upload(client, name):
    files = {"file": (name, PDF_BYTES, "application/pdf")}
    return client.post("/upload_pdf", files=files).json()


def ask(client, session_id, question="What is this about?", new_session=False):
    body = {"question": question, "session_id": session_id, "new_session": new_session}
    return client.post("/chat", json=body)


def test_questions_search_only_the_sessions_document(client, answered):
    a = upload(client, "a.pdf")
    b = upload(client, "b.pdf")

    ask(client, a["session_id"])
    ask(client, b["session_id"])
    ask(client, a["session_id"])

    assert answered == [a["document_id"], b["document_id"], a["document_id"]]


def test_answer_includes_sources(client):
    a = upload(client, "a.pdf")
    body = ask(client, a["session_id"]).json()
    assert body["sources"] == [{"ref": 1, "page": 2}]


def test_new_session_keeps_same_document(client, answered, fake_db):
    a = upload(client, "a.pdf")
    body = ask(client, a["session_id"], new_session=True).json()
    assert body["session_id"] != a["session_id"]
    assert fake_db.sessions[body["session_id"]] == a["document_id"]


def test_unknown_session_returns_404(client):
    assert ask(client, str(uuid.uuid4())).status_code == 404


def test_invalid_session_id_returns_400(client):
    assert ask(client, "not-a-uuid").status_code == 400
