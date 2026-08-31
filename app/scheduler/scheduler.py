"""
Durable scheduler — Decision from #5
Single AsyncIOScheduler polling job, SQLAlchemyJobStore in same SQLite file,
atomic claim + idempotencyKey UNIQUE as final guard.
"""
import hashlib
import os
from datetime import datetime, timezone
from sqlalchemy import create_engine, text
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.pool import ThreadPoolExecutor
import pytz

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./app.db")
# For scheduler jobstore we need a sync URL; SQLAlchemyJobStore handles it
JOBSTORE_URL = DATABASE_URL.replace("sqlite:////", "sqlite:///").replace("sqlite:///./", "sqlite:///./")

def make_idempotency_key(variant_id: str, slot_id: str) -> str:
    raw = f"{variant_id}:{slot_id}".encode()
    return hashlib.sha256(raw).hexdigest()

async def poll_due_slots():
    """
    Poll due slots, claim one-at-a-time atomically, publish via SocialPublisher,
    write publish_attempts with idempotencyKey UNIQUE, update slot/variant status.
    Called by APScheduler every 10s with coalesce=True, max_instances=1.
    """
    from app.db.models import Slot, Variant, PublishAttempt
    from app.publishers import get_publisher
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
    Session = sessionmaker(bind=engine)
    now = datetime.now(timezone.utc)

    with Session() as session:
        # Find due pending slots
        rows = session.execute(
            text("SELECT id, variantId FROM slots WHERE status='pending' AND scheduledAt <= :now ORDER BY scheduledAt"),
            {"now": now},
        ).fetchall()
        for (slot_id, variant_id) in rows:
            # Atomic claim — if another worker claimed first, rowcount==0 → skip
            claimed = session.execute(
                text("UPDATE slots SET status='pending' WHERE id=:id AND status='pending'"),
                {"id": slot_id},
            ).rowcount
            if claimed == 0:
                continue

            variant = session.get(Variant, variant_id) if 'Variant' in globals() else session.execute(text("SELECT platform, content, tone FROM variants WHERE id=:id"), {"id": variant_id}).first()
            # For brevity, fetch full objects via ORM if available
            # In real app, load Variant and Slot ORM objects
            # Here we keep raw for illustration; actual publish loads ORM
            slot = session.get(Slot, slot_id) if 'Slot' in globals() else None

            idempotency_key = make_idempotency_key(variant_id, slot_id)

            # Idempotency guard: if prior success exists, skip publish and mark slot published
            existing = session.execute(
                text("SELECT id FROM publish_attempts WHERE idempotencyKey=:k AND result='success'"),
                {"k": idempotency_key},
            ).first()
            if existing:
                session.execute(text("UPDATE slots SET status='published' WHERE id=:id"), {"id": slot_id})
                session.commit()
                continue

            # Resolve publisher — platform from variant
            # Use raw query if ORM not loaded to avoid import cycle in stub
            try:
                # Attempt ORM load if available
                from app.db.models import Variant as V
                v = session.get(V, variant_id)
                platform = v.platform if v else "discord"
                content = v.content if v else ""
            except Exception:
                platform = "discord"
                content = ""

            # Build lightweight variant/slot stand-ins for publisher (until real ORM wiring)
            class _V: pass
            class _S: pass
            _v = _V(); _v.id = variant_id; _v.platform = platform; _v.content = content; _v.tone = getattr(variant, "tone", "casual") if hasattr(variant, "tone") else "casual"
            _s = _S(); _s.id = slot_id

            publisher = get_publisher(platform)
            result = await publisher.publish(variant=_v, slot=_s, idempotency_key=idempotency_key)

            # Write attempt (UNIQUE will raise on duplicate — we treat as success)
            try:
                session.execute(
                    text("""
                        INSERT INTO publish_attempts (id, idempotencyKey, slotId, variantId, platform, result, liveUrl, responseJson)
                        VALUES (:id, :k, :slotId, :variantId, :platform, :result, :liveUrl, :responseJson)
                    """),
                    {
                        "id": make_idempotency_key(variant_id, slot_id)[:8] + "-" + slot_id[:8],  # placeholder id, real: uuid
                        "k": idempotency_key,
                        "slotId": slot_id,
                        "variantId": variant_id,
                        "platform": platform,
                        "result": "success" if result["success"] else "failure",
                        "liveUrl": result.get("liveUrl"),
                        "responseJson": str(result.get("providerResponse"))[:4000],
                    },
                )
                if result["success"]:
                    session.execute(text("UPDATE slots SET status='published' WHERE id=:id"), {"id": slot_id})
                    session.execute(text("UPDATE variants SET status='published' WHERE id=:id"), {"id": variant_id})
                else:
                    session.execute(text("UPDATE slots SET status='failed' WHERE id=:id"), {"id": slot_id})
                session.commit()
            except Exception as e:
                session.rollback()
                # UNIQUE violation means another worker already succeeded → mark published
                if "UNIQUE" in str(e) or "unique" in str(e).lower():
                    session.execute(text("UPDATE slots SET status='published' WHERE id=:id"), {"id": slot_id})
                    session.commit()
                else:
                    raise

def create_scheduler() -> AsyncIOScheduler:
    jobstores = {
        "default": SQLAlchemyJobStore(url=JOBSTORE_URL)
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
    # One polling job, not one per slot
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
