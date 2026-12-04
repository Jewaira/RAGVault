# routes/chat.py
import uuid

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from db.chat import create_session, get_chat_history, get_session_document, store_chat_history
from rag import answer_question

router = APIRouter()


class ChatRequest(BaseModel):
    question: str
    session_id: str            # from the /upload_pdf response
    new_session: bool = False  # True = start a fresh conversation on the same document


def _check_uuid(value: str) -> str:
    try:
        return str(uuid.UUID(value))
    except ValueError:
        raise HTTPException(status_code=400, detail="session_id must be a valid UUID")


@router.post("/chat")
async def api_chat(request: Request, body: ChatRequest):
    pool = request.app.state.pool
    session_id = _check_uuid(body.session_id)

    # Each session belongs to one uploaded document
    document_id = await get_session_document(pool, session_id)
    if document_id is None:
        raise HTTPException(
            status_code=404,
            detail="Session not found. Upload a PDF via POST /upload_pdf to start one.",
        )

    if body.new_session:
        session_id = await create_session(
            pool, history_name=body.question[:50], document_id=document_id
        )

    result = await answer_question(body.question, document_id)

    message_id = await store_chat_history(
        pool, session_id=session_id, question=body.question, answer=result["answer"]
    )

    return {
        "session_id": session_id,
        "message_id": message_id,
        "question": body.question,
        "answer": result["answer"],
        "sources": result["sources"],
    }


@router.get("/get_session")
async def api_get_session(request: Request, session_id: str = Query(...)):
    """Retrieve full chat history for a session."""
    session_id = _check_uuid(session_id)
    history = await get_chat_history(request.app.state.pool, session_id)
    if not history:
        raise HTTPException(status_code=404, detail="No session found")
    return {"session_id": session_id, "history": history}
