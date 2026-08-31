"""
FastAPI entry — Decision from #10 (one-command run)
Bare uvicorn primary: pip install -r requirements.txt && uvicorn app.main:app --reload
Creates DB tables + shared SQLite scheduler (AsyncIOScheduler + SQLAlchemyJobStore).
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.api.routes import router
from app.scheduler import create_scheduler
from app.db.models import Base
from sqlalchemy import create_engine
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./app.db")
# For SQLite sync engine for DDL
SYNC_URL = DATABASE_URL.replace("sqlite:////", "sqlite:///")

engine = create_engine(SYNC_URL, connect_args={"check_same_thread": False})

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables (posts, variants, slots, publish_attempts) + WAL
    Base.metadata.create_all(bind=engine)
    try:
        with engine.begin() as conn:
            conn.exec_driver_sql("PRAGMA journal_mode=WAL;")
            conn.exec_driver_sql("PRAGMA foreign_keys=ON;")
    except Exception:
        pass
    # Start durable scheduler (shares same DB file)
    scheduler = create_scheduler()
    scheduler.start()
    app.state.scheduler = scheduler
    yield
    scheduler.shutdown()

app = FastAPI(
    title="Social Media Studio",
    description="One post in, durable multi-platform campaign out — SocialPublisher + idempotent scheduling",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(router)

@app.get("/health")
async def health():
    return {"status": "ok", "db": DATABASE_URL}
