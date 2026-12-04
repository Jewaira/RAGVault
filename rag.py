"""RAG pipeline: index PDFs and answer questions with page citations.

Every uploaded PDF gets its own document_id. Its chunks are stored in one shared
Chroma collection, tagged with that id, and questions only search the chunks of
the document that belongs to the user's session.
"""
import os
from functools import lru_cache
from typing import Dict, List

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

load_dotenv()

CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_db")
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
EMBEDDING_MODEL_ID = os.getenv("EMBEDDING_MODEL_ID", "amazon.titan-embed-text-v2:0")
LLM_MODEL_ID = os.getenv("LLM_MODEL_ID", "us.anthropic.claude-haiku-4-5-20251001-v1:0")
TOP_K = int(os.getenv("TOP_K", "4"))

NO_ANSWER = "I couldn't find the answer to that in this document."


# --- Models and vector store (created on first use, so tests run without AWS) ---

@lru_cache(maxsize=1)
def _bedrock_client():
    import boto3

    return boto3.client(service_name="bedrock-runtime", region_name=AWS_REGION)


@lru_cache(maxsize=1)
def get_llm():
    from langchain_aws import ChatBedrock

    return ChatBedrock(
        model_id=LLM_MODEL_ID,
        client=_bedrock_client(),
        provider="anthropic",
        model_kwargs={"temperature": 0.0},
    )


@lru_cache(maxsize=1)
def get_vectorstore():
    from chromadb.config import Settings
    from langchain_aws import BedrockEmbeddings
    from langchain_community.vectorstores import Chroma

    embeddings = BedrockEmbeddings(client=_bedrock_client(), model_id=EMBEDDING_MODEL_ID)
    return Chroma(
        collection_name="ragvault",
        persist_directory=CHROMA_PATH,
        embedding_function=embeddings,
        client_settings=Settings(anonymized_telemetry=False),
    )


# --- Indexing ---

def load_pdf(file_path: str) -> List[Document]:
    from langchain_community.document_loaders import PyPDFLoader

    return PyPDFLoader(file_path).load()


def split_documents(pages: List[Document]) -> List[Document]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    return splitter.split_documents(pages)


def tag_chunks(chunks: List[Document], document_id: str, filename: str) -> List[Document]:
    """Attach the document id, file name and a 1-based page number to every chunk."""
    for chunk in chunks:
        page = chunk.metadata.get("page", 0)
        chunk.metadata = {
            "document_id": document_id,
            "filename": filename,
            "page": int(page) + 1,
        }
    return chunks


def index_document(file_path: str, document_id: str, filename: str) -> int:
    """Load a PDF, split it and add its chunks to the vector store. Returns the chunk count."""
    chunks = tag_chunks(split_documents(load_pdf(file_path)), document_id, filename)
    if not chunks:
        return 0
    ids = [f"{document_id}-{i}" for i in range(len(chunks))]
    get_vectorstore().add_documents(chunks, ids=ids)
    return len(chunks)


# --- Answering ---

def build_prompt(question: str, docs: List[Document]) -> str:
    """Number each retrieved chunk so the model can cite it as [1], [2], ..."""
    context = "\n\n".join(
        f"[{i}] (page {d.metadata.get('page', '?')})\n{d.page_content}"
        for i, d in enumerate(docs, start=1)
    )
    return (
        "You answer questions using only the numbered sources below.\n"
        "Cite the sources you use in square brackets, like [1] or [2][3].\n"
        f"If the sources don't contain the answer, reply exactly: \"{NO_ANSWER}\"\n\n"
        f"Sources:\n{context}\n\n"
        f"Question: {question}\nAnswer:"
    )


def format_sources(docs: List[Document]) -> List[Dict]:
    return [
        {
            "ref": i,
            "filename": d.metadata.get("filename"),
            "page": d.metadata.get("page"),
            "snippet": d.page_content[:200],
        }
        for i, d in enumerate(docs, start=1)
    ]


async def answer_question(question: str, document_id: str) -> Dict:
    """Retrieve chunks from this document only, then answer with citations."""
    retriever = get_vectorstore().as_retriever(
        search_kwargs={"k": TOP_K, "filter": {"document_id": document_id}}
    )
    docs = await retriever.ainvoke(question)
    if not docs:
        return {"answer": NO_ANSWER, "sources": []}

    response = await get_llm().ainvoke(build_prompt(question, docs))
    return {"answer": response.content, "sources": format_sources(docs)}
