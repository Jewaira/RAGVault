"""Uses a real Chroma store with fake embeddings to check documents stay separate."""
import asyncio

import pytest
from langchain_community.embeddings import FakeEmbeddings
from langchain_core.documents import Document

import rag


@pytest.fixture
def store(tmp_path, monkeypatch):
    from chromadb.config import Settings
    from langchain_community.vectorstores import Chroma

    vs = Chroma(
        collection_name="test",
        persist_directory=str(tmp_path / "chroma"),
        embedding_function=FakeEmbeddings(size=32),
        client_settings=Settings(anonymized_telemetry=False),
    )
    monkeypatch.setattr(rag, "get_vectorstore", lambda: vs)
    return vs


def fake_pdf(texts):
    return lambda path: [Document(page_content=t, metadata={"page": i}) for i, t in enumerate(texts)]


def test_second_pdf_is_indexed_and_kept_separate(store, monkeypatch):
    monkeypatch.setattr(rag, "load_pdf", fake_pdf(["Apples are red.", "Apples grow on trees."]))
    rag.index_document("a.pdf", "doc-a", "apples.pdf")

    monkeypatch.setattr(rag, "load_pdf", fake_pdf(["Rockets need fuel."]))
    rag.index_document("b.pdf", "doc-b", "rockets.pdf")

    retriever = store.as_retriever(search_kwargs={"k": 4, "filter": {"document_id": "doc-b"}})
    docs = asyncio.run(retriever.ainvoke("anything"))
    assert docs, "the second PDF should be searchable"
    assert {d.metadata["filename"] for d in docs} == {"rockets.pdf"}
