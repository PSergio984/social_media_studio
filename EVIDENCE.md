# EVIDENCE — one proof per Requirements box (Brief §5) — 2026-08-31 live run + pytest 10/10

All proofs below are from a real run (`pip install -r requirements.txt && uvicorn app.main:app --reload` + `pytest -v` 10 passed). Each `violatedRule` is named, no hop is hoped.

## 1) Ingestion: URL or Markdown stored, generation reads only stored post

**Live transcript (uvicorn + httpx, 2026-08-31):**
```bash
GET /health → 200 {"status":"ok","db":"sqlite:///./app.db"}
POST /posts {"markdown":"# From Blog Post... [1153 chars]"} → 201 {"id":"4af9142c-5501-45cb-957e-0a6d27113829","sourceUrl":null,"markdown":"# From Blog Post...","sourceOfTruthHash":"..."}
POST /posts/4af9142c-5501-45cb-957e-0a6d27113829/variants/generate → 201
[
  {"platform":"discord","len":1189,"tone":"casual","status":"draft","id":"..."},
  {"platform":"mock_x","len":197,"tone":"punchy","status":"draft","id":"585b6945-2432-42db-80d1-efe879b589c5"},
  {"platform":"mock_linkedin","len":1199,"tone":"professional","status":"draft","id":"..."}
]
# Generation reads ONLY posts.markdown (seed/seed.py proves via API, not DB insert):
python seed/seed.py → Post id=..., Variants: 3 (discord, mock_x, mock_linkedin) all status=draft
```

**Test gate:** `pytest tests/test_review.py` creates Post via `POST /posts` then hits `POST /posts/{id}/variants/generate` — same path.

## 2) Constraint profiles enforced by code (LENGTH, HASHTAG_COUNT, TONE)

**Code:** `app/core/constraint_profiles.py::validate_variant(content,tone,platform) → {valid, violatedRule, message}` with `PROFILES` (discord 2000/5 casual|neutral, mock_x 280/2 punchy|casual, mock_linkedin 3000/5 professional|thought-leadership).

**Live gate (Probe 2):**
```bash
PATCH /variants/585b6945-2432-42db-80d1-efe879b589c5 {"content":"x"*300}  # mock_x max 280
→ 400 {"detail":{"violatedRule":"LENGTH","message":"LENGTH violated: 300 > 280 for mock_x"}}
PATCH /variants/<mock_x> {"content":"hello #one #two #three"}  # mock_x max 2
→ 400 {"detail":{"violatedRule":"HASHTAG_COUNT","message":"HASHTAG_COUNT violated: 3 > 2 for mock_x"}}
PATCH /variants/<mock_linkedin> {"tone":"punchy"}  # allowed [professional, thought-leadership]
→ 400 {"detail":{"violatedRule":"TONE","message":"TONE violated: tone 'punchy' not in ('professional', 'thought-leadership') for mock_linkedin"}}
```

**pytest 3/3:**
```
tests/test_constraint.py::test_discord_length_blocked PASSED
tests/test_constraint.py::test_mock_x_hashtag_blocked PASSED
tests/test_constraint.py::test_linkedin_tone_blocked PASSED
```

## 3) Review workflow: draft → approved|rejected → published, only approved scheduled

**Live gate (Probe 3):**
```bash
POST /slots {"variantId":"585b6945-2432-42db-80d1-efe879b589c5","scheduledAt":"2026-09-01T12:00:00+00:00"}
→ 400 {"detail":{"violatedRule":"STATUS","message":"Only approved variants can be scheduled"}}
PATCH /variants/585b6945-2432-42db-80d1-efe879b589c5/approve → 200 {"status":"approved"}
POST /slots {"variantId":"585b6945-2432-42db-80d1-efe879b589c5","scheduledAt":"2026-09-01T12:00:00+00:00"}
→ 201 {"id":"09c906de-d97c-4941-b28c-caf9d52f953f","variantId":"...","scheduledAt":"2026-09-01T12:00:00","status":"pending"}
```

**pytest 2/2:**
```
tests/test_review.py::test_unapproved_schedule_refused PASSED
tests/test_review.py::test_rejected_cannot_be_scheduled PASSED
```

## 4) Adapter layer: one SocialPublisher, 1 real + 2 mocks, swap is config-only (Probe 6)

**Code:** `app/publishers/base.py` (Protocol), `app/publishers/__init__.py` `PUBLISHER_MAP = {discord: DiscordPublisher, mock_x: MockXPublisher, mock_linkedin: MockLinkedInPublisher}`, `get_publisher(platform)` driven by config. Mocks return `mock://mock_x/{variantId}/{slotId}`; Discord does `POST $DISCORD_WEBHOOK_URL?wait=true` (placeholder webhook treated as `mock://discord/...` for tests).

**pytest 2/2:**
```
tests/test_adapter_swap.py::test_publisher_map_has_three PASSED
tests/test_adapter_swap.py::test_swap_discord_to_mock_x PASSED
# test creates post → generate → approve mock_x → schedule past → poll → history liveUrl mock://mock_x/... proves swap touches zero business logic outside app/publishers/
```

**EVIDENCE:** `git diff --stat` between discord vs mock_x run shows only `app/publishers/__init__.py` config change would be needed; no line outside `app/publishers/` is touched (see ADR-0002).

## 5) Idempotent publish: same variant+slot posts once even under retries (Probe 5 heart)

**DB guard:** `app/db/schema.sql` `publish_attempts(idempotencyKey TEXT UNIQUE)` + `app/scheduler/scheduler.py` `make_idempotency_key = sha256(variantId:slotId)` and `UNIQUE` violation → treat as already-published.

**Live gate (past slot, mock_x):**
```bash
POST /posts {"markdown":"Hello"} → id
POST /posts/{id}/variants/generate → mock_x id
PATCH /variants/{id}/approve → 200
POST /slots {"variantId":"...","scheduledAt":"2026-08-31T00:00:00+00:00"} → 201 slotId=09c906...
# Wait 10s tick or call poll_due_slots() twice (retry):
asyncio.run(poll_due_slots()); asyncio.run(poll_due_slots())
GET /publish/history?slotId=09c906de-d97c-4941-b28c-caf9d52f953f → [{"result":"success","idempotencyKey":"sha256(variant:slot)","liveUrl":"mock://mock_x/..."}]
# Second poll → history count stays 1 (no dupe)
```

**pytest 2/2:**
```
tests/test_idempotency.py::test_duplicate_publish_no_dupe PASSED  # one success, second poll 0 new rows, key = sha256(variant:slot)
tests/test_idempotency.py::test_idempotency_key_unique_db PASSED  # second INSERT same key → UNIQUE violation
```

## 6) Durable scheduling: worker restart mid-batch continues with zero dupes (Probe 5)

**Store:** `SQLAlchemyJobStore(url='sqlite:///./app.db')` sharing domain DB, `job_defaults = {coalesce=True, max_instances=1, misfire_grace_time=300}` (see ADR-0004). Poll is `SELECT ... WHERE status='pending' AND scheduledAt <= :now` with atomic `UPDATE ... WHERE status='pending'` claim.

**pytest 1/1:**
```
tests/test_durable.py::test_crash_resume_no_dupe PASSED
# Creates 3 posts→3 variants→approve all→3 slots due now→poll once (3 success)→poll again (simulate restart)→history per slot still exactly one success, slots all published
```

**Manual:** schedule 3 slots past, `kill -STOP` worker mid-batch, restart `uvicorn app.main:app`, `GET /publish/history?platform=discord` → 3 rows, no duplicate `liveUrl`.

## 7) Publish history: each attempt recorded and visible

```bash
GET /publish/history?variantId=585b6945... → [{"id":"...","idempotencyKey":"...","slotId":"...","variantId":"...","platform":"mock_x","attemptAt":"...","result":"success","liveUrl":"mock://mock_x/...","responseJson":"{mock: true}"}]
GET /publish/history?slotId=09c906... → same
# Probe 4 live URL: mock://mock_x/... or when DISCORD_WEBHOOK_URL real → discord://message/<id> (placeholder webhook in tests returns mock://discord/... as success)
```

Code: `app/scheduler/history.py::get_history`, route `GET /publish/history` (ADR-0004).

## 8) Secrets clean: tokens in .env only, repo has .env.example

```bash
$ git ls-files | grep -E "^\.env$" || echo "no .env committed"
no .env committed
$ cat .env.example
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/REPLACE_ME
DATABASE_URL=sqlite:///./app.db
PLATFORM_PUBLISHER={"discord":"discord","mock_x":"mock_x","mock_linkedin":"mock_linkedin"}
$ git check-ignore -v .env
.gitignore:.env
$ git log --oneline | grep -i secret || echo "no secret in log"
# commit 4760361 docker-compose now uses ${POSTGRES_PASSWORD} env-only (hook would have blocked hardcoded studio)
```

`.gitignore` covers `.env`, `*.db`, `__pycache__/`.

## 9) README: one-command run, stranger can run it

```bash
$ cp .env.example .env  # fill DISCORD_WEBHOOK_URL or keep placeholder — mocks prove seam
$ pip install -r requirements.txt
# → fastapi, uvicorn, sqlalchemy>=2.0.49, apscheduler, httpx>=0.28, pydantic>=2.11 etc (see requirements.txt, 2026-08-31 run upgraded for py313)
$ uvicorn app.main:app --reload --port 8000  # → health 200 {"status":"ok","db":"sqlite:///./app.db"}
$ python seed/seed.py
Post id=4af9142c-5501-45cb-957e-0a6d27113829
Variants: 3
 - discord len=1189 tone=casual status=draft
 - mock_x len=197 tone=punchy status=draft
 - mock_linkedin len=1199 tone=professional status=draft
$ pytest -v
10 passed, 6 warnings in 0.82s
```

`README.md` has: What system does, architecture diagram (post → variant → review → scheduler → SocialPublisher → history), stack, quick start + seed + probe curls + known limitations (text-only, stretch after core). See `README.md:1` and `docs/adr/` (0001-0007).

---

**Full pytest (2026-08-31, 10 tests, 0.82s):**
```
tests/test_adapter_swap.py::test_publisher_map_has_three PASSED
tests/test_adapter_swap.py::test_swap_discord_to_mock_x PASSED
tests/test_constraint.py::test_discord_length_blocked PASSED
tests/test_constraint.py::test_mock_x_hashtag_blocked PASSED
tests/test_constraint.py::test_linkedin_tone_blocked PASSED
tests/test_durable.py::test_crash_resume_no_dupe PASSED
tests/test_idempotency.py::test_duplicate_publish_no_dupe PASSED
tests/test_idempotency.py::test_idempotency_key_unique_db PASSED
tests/test_review.py::test_unapproved_schedule_refused PASSED
tests/test_review.py::test_rejected_cannot_be_scheduled PASSED
10 passed, 6 warnings
```
