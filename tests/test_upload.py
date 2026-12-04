import os

from tests.conftest import PDF_BYTES


def upload(client, name, content=PDF_BYTES):
    return client.post("/upload_pdf", files={"file": (name, content, "application/pdf")})


def test_each_upload_gets_its_own_document(client, indexed):
    first = upload(client, "a.pdf").json()
    second = upload(client, "b.pdf").json()
    assert first["document_id"] != second["document_id"]
    assert [c["filename"] for c in indexed] == ["a.pdf", "b.pdf"]


def test_file_is_saved_under_generated_name(client, indexed):
    upload(client, "../../evil.pdf")
    saved = indexed[0]["path"]
    assert os.path.basename(saved) == f"{indexed[0]['document_id']}.pdf"
    assert ".." not in saved
    assert indexed[0]["filename"] == "evil.pdf"


def test_rejects_non_pdf_name(client):
    assert upload(client, "notes.txt").status_code == 400


def test_rejects_fake_pdf_content(client):
    assert upload(client, "fake.pdf", b"hello").status_code == 400


def test_accepts_uppercase_extension(client):
    assert upload(client, "REPORT.PDF").status_code == 200
