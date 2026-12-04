# routes/pdf.py
import asyncio
import logging
import os
import uuid

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from db.chat import create_session
from rag import index_document

logger = logging.getLogger(__name__)
router = APIRouter()

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "uploaded_pdfs")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))


def validate_pdf(filename: str, content: bytes) -> str:
    """Return a safe display name, or raise 400 if this isn't a usable PDF."""
    display_name = os.path.basename(filename or "").strip()
    if not display_name.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    if not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="The file is not a valid PDF")
    if len(content) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"PDF is larger than {MAX_UPLOAD_MB} MB")
    return display_name


@router.post("/upload_pdf")
async def upload_pdf(request: Request, file: UploadFile = File(...)):
    """Upload a PDF, index it, and start a chat session tied to that document."""
    content = await file.read()
    display_name = validate_pdf(file.filename, content)

    # Save under a generated name so the user's file name never becomes a path
    document_id = str(uuid.uuid4())
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    file_path = os.path.join(UPLOAD_DIR, f"{document_id}.pdf")
    with open(file_path, "wb") as f:
        f.write(content)

    chunks = await asyncio.to_thread(index_document, file_path, document_id, display_name)
    if chunks == 0:
        raise HTTPException(status_code=422, detail="No text could be extracted from this PDF")

    session_id = await create_session(
        request.app.state.pool, history_name=display_name, document_id=document_id
    )
    logger.info("Indexed %s (%d chunks) as %s", display_name, chunks, document_id)

    return {
        "message": f"'{display_name}' uploaded and processed successfully",
        "filename": display_name,
        "document_id": document_id,
        "chunks": chunks,
        "session_id": session_id,
        "status": "ready",
    }
