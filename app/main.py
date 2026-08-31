"""
FastAPI entry — Decision from #10 (one-command run)
Bare uvicorn primary: pip install -r requirements.txt && uvicorn app.main:app --reload
Creates DB tables + shared SQLite scheduler (AsyncIOScheduler + SQLAlchemyJobStore).
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.api.routes import router
from app.scheduler import create_scheduler
from app.db.session import init_db, DATABASE_URL

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables (posts, variants, slots, publish_attempts) + WAL + FK
    init_db()
    # Start durable scheduler (shares same DB file via SQLAlchemyJobStore)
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
