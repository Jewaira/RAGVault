# app.py
import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI

from db.config import DBConfig
from db.init import create_database_if_not_exists, get_pool, init_db
from routes.chat import router as chat_router
from routes.pdf import UPLOAD_DIR, router as pdf_router

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # STARTUP
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    config = DBConfig()
    await create_database_if_not_exists(config)
    app.state.pool = await get_pool(config)
    await init_db(app.state.pool)
    logger.info("Database ready")

    yield

    # SHUTDOWN
    await app.state.pool.close()


app = FastAPI(title="RAGVault", lifespan=lifespan)
app.include_router(pdf_router)
app.include_router(chat_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
