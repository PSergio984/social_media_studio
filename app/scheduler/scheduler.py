"""
Durable scheduler — hardened for Probe 5 (crash-resume, zero dupes)
Single AsyncIOScheduler polling job, SQLAlchemyJobStore in same SQLite file,
atomic claim + idempotencyKey UNIQUE as final guard.
Decision from #5.
"""
import hashlib
import os
import uuid
from datetime import datetime, timezone
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.pool import ThreadPoolExecutor
import pytz

def make_idempotency_key(variant_id: str, slot_id: str) -> str:
    # Kept for backward compat — new code should use IdempotencyKey.of
    from app.core.idempotency import IdempotencyKey
    return str(IdempotencyKey.of(variant_id, slot_id))

def _get_session():
    """Create a fresh Session bound to current DATABASE_URL (respects test override) — reuses get_engine_for_url."""
    from sqlalchemy.orm import sessionmaker
    from app.db.models import Base
    from app.db.session import get_engine_for_url
    url = os.getenv("DATABASE_URL", "sqlite:///./app.db")
    eng = get_engine_for_url(url)
    # Ensure tables exist for this URL (test.db may be fresh)
    try:
        Base.metadata.create_all(bind=eng)
        with eng.begin() as conn:
            conn.exec_driver_sql("PRAGMA journal_mode=WAL;")
            conn.exec_driver_sql("PRAGMA foreign_keys=ON;")
    except Exception:
        pass
    return sessionmaker(bind=eng)()

async def poll_due_slots():
    """
    Poll due slots, claim atomically, publish via SocialPublisher,
    write publish_attempts with idempotencyKey UNIQUE, update slot/variant.
    Handles UNIQUE violation as already-published (idempotent).
    Uses current DATABASE_URL (so tests with test.db work).
    """
    from app.db.models import Variant, Slot, PublishAttempt
    from app.publishers import get_publisher

    db = _get_session()
    try:
        now = datetime.now(timezone.utc)
        # Recover any publishing slots that never reached success (crash mid-publish) — treat as pending again
        db.execute(
            text("UPDATE slots SET status='pending' WHERE status='publishing' AND id NOT IN (SELECT slotId FROM publish_attempts WHERE result='success')"),
        )
        db.commit()
        # Find due pending slots — use ORM for correct datetime comparison
        rows = db.execute(
            text("SELECT id, variantId FROM slots WHERE status='pending' AND scheduledAt <= :now ORDER BY scheduledAt ASC"),
            {"now": now},
        ).fetchall()
        for row in rows:
            slot_id, variant_id = row[0], row[1]
            # Atomic claim: move pending → publishing so concurrent poll sees rowcount 0 and skips publish
            claimed = db.execute(
                text("UPDATE slots SET status='publishing' WHERE id=:id AND status='pending'"),
                {"id": slot_id},
            ).rowcount
            db.commit()
            if claimed == 0:
                continue

            variant = db.get(Variant, variant_id)
            slot = db.get(Slot, slot_id)
            if not variant or not slot:
                continue

            idempotency_key = make_idempotency_key(variant_id, slot_id)

            # Idempotency guard: already succeeded ?
            existing = db.execute(
                text("SELECT id FROM publish_attempts WHERE idempotencyKey=:k AND result='success'"),
                {"k": idempotency_key},
            ).first()
            if existing:
                slot.status = "published"
                variant.status = "published"
                db.commit()
                continue

            # Publish via adapter
            publisher = get_publisher(variant.platform)
            # Build lightweight objects for publisher (uses .content etc)
            try:
                result = await publisher.publish(variant=variant, slot=slot, idempotency_key=idempotency_key)
            except Exception as e:
                result = {"success": False, "liveUrl": None, "error": str(e)[:500], "providerResponse": {"exception": str(e)[:1000]}}

            # Write attempt — handle UNIQUE race
            attempt_id = str(uuid.uuid4())
            try:
                attempt = PublishAttempt(
                    id=attempt_id,
                    idempotencyKey=idempotency_key,
                    slotId=slot_id,
                    variantId=variant_id,
                    platform=variant.platform,
                    result="success" if result.get("success") else "failure",
                    liveUrl=result.get("liveUrl"),
                    responseJson=str(result.get("providerResponse"))[:4000] if result.get("providerResponse") else None,
                )
                db.add(attempt)
                if result.get("success"):
                    slot.status = "published"
                    variant.status = "published"
                else:
                    slot.status = "failed"
                db.commit()
            except Exception as e:
                db.rollback()
                msg = str(e).lower()
                if "unique" in msg or "idempotencykey" in msg:
                    # Another worker already succeeded
                    slot.status = "published"
                    # Also ensure variant marked published if attempt succeeded elsewhere
                    existing_success = db.execute(
                        text("SELECT result FROM publish_attempts WHERE idempotencyKey=:k AND result='success'"),
                        {"k": idempotency_key},
                    ).first()
                    if existing_success:
                        variant.status = "published"
                    db.commit()
                else:
                    # Mark failed on other errors
                    try:
                        slot.status = "failed"
                        db.commit()
                    except Exception:
                        db.rollback()
                    raise
    finally:
        db.close()

def create_scheduler() -> AsyncIOScheduler:
    # Share same SQLite file for job persistence — read env at call time (test override)
    jobstore_url = os.getenv("DATABASE_URL", "sqlite:///./app.db")
    jobstores = {
        "default": SQLAlchemyJobStore(url=jobstore_url)
    }
    executors = {
        "default": ThreadPoolExecutor(20),
    }
    job_defaults = {
        "coalesce": True,
        "max_instances": 1,
        "misfire_grace_time": 300,
    }
    scheduler = AsyncIOScheduler(
        jobstores=jobstores,
        executors=executors,
        job_defaults=job_defaults,
        timezone=pytz.utc,
    )
    scheduler.add_job(
        poll_due_slots,
        "interval",
        seconds=10,
        id="poll-due",
        coalesce=True,
        max_instances=1,
        misfire_grace_time=300,
        replace_existing=True,
    )
    return scheduler
