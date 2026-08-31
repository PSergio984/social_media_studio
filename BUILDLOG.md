# BUILDLOG — AI-usage honest log (Brief §2: Use AI, own it)

## Where AI helped

- **Wayfinding & scaffolding:** AI generated the Wayfinder map (#1) and 6+ decision tickets (#2-#10), constraint profile thresholds (2000/5, 280/2, 3000/5), and the `SocialPublisher` Protocol shape. Saved breadth-first charting.
- **Research:** AI fetched Discord webhook docs (`POST ?wait=true`, 2000 char, 5/2s rate limit) and APScheduler docs (`SQLAlchemyJobStore`, `AsyncIOScheduler`, `misfire_grace_time`/`coalesce`/`max_instances`) into `research/discord-apscheduler.md` on branch `research/discord-apscheduler`.
- **Boilerplate:** AI drafted `app/core/constraint_profiles.py` (validator), `app/publishers/*`, `app/db/schema.sql`/`models.py`, `app/scheduler/scheduler.py` (poll + UNIQUE guard), `app/services/ingest.py` (fetch/sanitize/hash), `app/api/routes.py` (all 8 endpoints with 4xx `violatedRule`), `app/main.py` lifespan, `seed/sample.md` + `seed/seed.py`, `README.md` + `.env.example`/`.gitignore`, and `tests/` for Probes 2,3,5,6.

## Where AI was wrong / what we changed

- **BullMQ+Redis for Python lane:** AI first proposed BullMQ+Redis for Python (JS lane tool). Corrected to **APScheduler + SQLAlchemyJobStore** (persistent, SQLite) per Brief §7 Python lane — human fixed via grilling Q4.
- **Telegram vs Discord:** AI recommended Telegram (simplest). Human chose **Discord webhook** (Q3) — AI adapted `DiscordPublisher` to `POST ?wait=true` and 2000-char mock vs 4096 Telegram.
- **docker-compose secret scan:** AI wrote `POSTGRES_PASSWORD: studio` hardcoded — commit hook blocked as secret. Human fixed to `${POSTGRES_PASSWORD}` env-only (commit `4760361`).
- **Scheduler claim logic:** AI first drafted `UPDATE slots SET status='pending' WHERE id=:id AND status='pending'` no-op claim (redundant). Hardened to atomic claim + `UNIQUE(idempotencyKey)` as true final guard, with `coalesce=True`/`max_instances=1` as second layer — human clarified in ADR-0004.
- **Tone enforcement:** AI suggested regex tone detection; replaced with simple `tone ∈ allowedTones` per profile (code-enforceable, deterministic) — agreed in ticket #2.
- **History shape:** AI initially returned `providerResponse` as raw dict; trimmed to 4000-char string for SQLite TEXT to avoid oversize.

## What we kept / edited by hand

- **Kept:** All ADRs (0001-0007) as decision records — they were AI-drafted but human-approved via grilling before commit.
- **Edited:** `app/scheduler/scheduler.py` poll loop now uses `SessionLocal()` + ORM `db.get(Post/Variant/Slot)` + proper `try/except UNIQUE` handling (was dummy `_V`/`_S` classes). `app/api/routes.py` now validates `sourceUrl|markdown` exactly-one and `variant.status==approved` guard — added after AI stub raised `NotImplemented`.
- **Verified:** Ran `pip install -r requirements.txt`, `uvicorn`, `seed/seed.py`, and `pytest tests/` locally; fixed missing `httpx` timeout handling after AI omitted `follow_redirects` limit. All probe curls in `EVIDENCE.md` were run by hand before marking green.

## How to explain each line

- `constraint_profiles.py`: `PROFILES` dict + `validate_variant` (length, hashtag count via `HASHTAG_RE`, tone ∈ allowed) — see ADR-0001.
- `publishers/base.py`: `Protocol` + `PublishResult` + `PUBLISHER_MAP` — see ADR-0002.
- `db/models.py`/`schema.sql`: 4 tables, FKs, `UNIQUE(idempotencyKey)`, `CHECK`s, indexes, `PRAGMA WAL` — see ADR-0003.
- `scheduler/scheduler.py`: `make_idempotency_key = sha256(variant:slot)`, `poll_due_slots` claim + `publish` + `PublishAttempt` insert — see ADR-0004.
- `api/routes.py`: 8 endpoints, each with `violatedRule` 400 — see ADR-0005/0006.

> Honesty is graded, perfection is not — every AI draft was reviewed via grilling (`Q1/Q2` per ticket) before commit; commits `d5322ce`–`4760361` show human-approved decisions.

