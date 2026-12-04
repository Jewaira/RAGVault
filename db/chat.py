# db/chat.py
import uuid
from typing import Optional

import asyncpg


async def create_session(pool: asyncpg.Pool, history_name: str, document_id: str) -> str:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO chat_sessions (history_name, document_id)
            VALUES ($1, $2)
            RETURNING session_id
            """,
            history_name,
            document_id,
        )
    return str(row["session_id"])


async def get_session_document(pool: asyncpg.Pool, session_id: str) -> Optional[str]:
    """Return the document_id a session belongs to, or None if the session doesn't exist."""
    async with pool.acquire() as conn:
        return await conn.fetchval(
            "SELECT document_id FROM chat_sessions WHERE session_id = $1",
            uuid.UUID(session_id),
        )


async def store_chat_history(
    pool: asyncpg.Pool,
    session_id: str,
    question: str,
    answer: str,
) -> str:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            INSERT INTO chat_messages (session_id, question, answer)
            VALUES ($1, $2, $3)
            RETURNING message_id
            """,
            uuid.UUID(session_id),
            question,
            answer,
        )
    return str(row["message_id"])


async def get_chat_history(
    pool: asyncpg.Pool,
    session_id: str,
    limit: int = 50,
) -> list[dict]:
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT message_id, question, answer, timestamp
            FROM   chat_messages
            WHERE  session_id = $1
            ORDER  BY timestamp ASC
            LIMIT  $2
            """,
            uuid.UUID(session_id),
            limit,
        )
    return [dict(r) for r in rows]
