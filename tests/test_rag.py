from langchain_core.documents import Document

from rag import NO_ANSWER, build_prompt, format_sources, tag_chunks


def test_tag_chunks_sets_document_and_1_based_page():
    chunks = [Document(page_content="x", metadata={"page": 0, "source": "/tmp/a.pdf"})]
    tagged = tag_chunks(chunks, "doc-1", "a.pdf")
    assert tagged[0].metadata == {"document_id": "doc-1", "filename": "a.pdf", "page": 1}


def test_prompt_numbers_sources_and_allows_no_answer():
    docs = [
        Document(page_content="Caching reduces latency.", metadata={"page": 3}),
        Document(page_content="Sharding splits data.", metadata={"page": 7}),
    ]
    prompt = build_prompt("What does caching do?", docs)
    assert "[1] (page 3)" in prompt
    assert "[2] (page 7)" in prompt
    assert NO_ANSWER in prompt
    assert prompt.rstrip().endswith("Answer:")


def test_format_sources():
    docs = [Document(page_content="a" * 300, metadata={"filename": "a.pdf", "page": 2})]
    sources = format_sources(docs)
    assert sources == [{"ref": 1, "filename": "a.pdf", "page": 2, "snippet": "a" * 200}]
