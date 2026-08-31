# Social Media Studio

One blog post in, a scheduled multi-platform campaign out. One stored post is the source of truth — each platform gets one validated variant (length, tone, hashtags), a person approves, and the scheduler publishes each approved variant **once** through the same `SocialPublisher` seam (Discord real + Mock X / Mock LinkedIn) with durable, resumable, idempotent history.

## Architecture

```
[blog post: URL or markdown]
        |
        v
 ingest + store (POST /posts, sourceOfTruthHash) ---> variant generator (templates + validate per ConstraintProfile)
        |                                                    |
        v                                                    v
 review workflow: draft -> approved | rejected (PATCH /variants/{id}/approve|reject|edit, POST /slots guard 4xx STATUS)
        |
        v
 scheduler (durable, resumable) — AsyncIOScheduler + SQLAlchemyJobStore (sqlite:///./app.db)
        |   poll-due 10s, coalesce=True, max_instances=1, misfire_grace_time=300
        |   atomic claim UPDATE ... WHERE status='pending' + idempotencyKey UNIQUE final guard
        v
 SocialPublisher interface — app/publishers/base.py
        +-- DiscordPublisher  (POST $DISCORD_WEBHOOK_URL?wait=true, liveUrl from message id)
        +-- MockXPublisher   (mock://mock_x/{variantId}/{slotId})
        +-- MockLinkedInPublisher (mock://mock_linkedin/...)
        |
        v
 publish history: GET /publish/history — one slot = one success, retries collapsed
```

Probes: 1 ingest+honest variants, 2 blocked variant names rule (LENGTH|HASHTAG_COUNT|TONE), 3 unapproved 4xx STATUS, 4 Discord live URL, 5 crash-resume zero dupes (UNIQUE), 6 config-only swap.

## Stack

Python **FastAPI** + **SQLite** (WAL, shared file `app.db` for domain + APScheduler) + **APScheduler** (`AsyncIOScheduler`, `SQLAlchemyJobStore`) + **Discord webhook** (1 POST) + mocks. See `requirements.txt` and `.env.example`.

## Quick start (one-command run — no Docker required)

```bash
cp .env.example .env
# Edit .env: put your Discord webhook URL in DISCORD_WEBHOOK_URL (or leave placeholder — mocks still work)
# https://discord.com — your server → channel → Integrations → Webhooks → New Webhook → Copy URL

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# In another terminal:
python seed/seed.py
# → POST /posts (from seed/sample.md) then POST /posts/{id}/variants/generate
# → prints 3 variant ids (discord, mock_x, mock_linkedin) all status=draft
```

**Probe 2 — blocked variant (names rule):**
```bash
# Try to generate with over-long content (mock_x 280) — returns 400
curl -X POST http://localhost:8000/posts -H 'Content-Type: application/json' -d '{"markdown":"'$(python -c "print('x'*400)")'"}' 
curl -X POST http://localhost:8000/posts/<postId>/variants/generate
# → 400 {violatedRule: LENGTH, message: 'LENGTH violated: 400 > 280 for mock_x'}
```

**Probe 3 — unapproved guard:**
```bash
curl -X POST http://localhost:8000/slots -H 'Content-Type: application/json' -d '{"variantId":"<draftId>","scheduledAt":"2026-09-01T12:00:00Z"}'
# → 400 {violatedRule: STATUS, message: 'Only approved variants can be scheduled'}
curl -X PATCH http://localhost:8000/variants/<draftId>/approve
curl -X POST http://localhost:8000/slots -H 'Content-Type: application/json' -d '{"variantId":"<draftId>","scheduledAt":"2026-09-01T12:00:00Z"}'
# → 201 {id, status: pending}
```

**Probe 4 — live Discord (when webhook in .env):**
```bash
# Approve + schedule 2 minutes out, wait for poll-due tick (10s)
curl https://discord.com/api/webhooks/... # see publish history
curl http://localhost:8000/publish/history?variantId=<id>
# → [{result: success, liveUrl: 'discord://message/...'}]
# Mocks always return mock://...
```

**Probe 5 — crash-resume:**
```bash
# Schedule 3 slots, kill worker mid-batch (Ctrl+C), restart: uvicorn app.main:app --reload
# History shows exactly one success per slot:
curl http://localhost:8000/publish/history?slotId=<slotId>
```

**Probe 6 — config swap (no code change):**
```bash
# In .env set PLATFORM_PUBLISHER={"discord":"mock_x",...} or change mapping in app/publishers/__init__.py
# Same campaign now publishes via mock_x: mock://mock_x/... (EVIDENCE.md shows)
```

## Seed

`seed/sample.md` (~800-char blog post) and `seed/seed.py` prove the ingest path via API (not DB insert) for Gate 2.

## EVIDENCE.md / BUILDLOG.md / .env.example

- `EVIDENCE.md` holds one proof per Requirements box (test name or curl transcript) — see [docs/adr/](docs/adr/).
- `BUILDLOG.md` logs where AI helped / was wrong.
- `.env.example` lists `DISCORD_WEBHOOK_URL`, `DATABASE_URL`, `PLATFORM_PUBLISHER`, `PORT`.

## Known limitations

Text-only campaigns; no image/media generation, no analytics/engagement tracking, no real Instagram/X/LinkedIn (mocks prove seam). Stretch goals (A/B, grounding, cost, multi-tenant) only after core ships — see `docs/adr/` and `CONTEXT.md`.

## Decisions

See [`CONTEXT.md`](CONTEXT.md) (glossary) and [`docs/adr/`](docs/adr/) (0001 constraint profiles, 0002 SocialPublisher, 0003 data model, 0004 scheduler, 0005 review workflow, 0006 ingestion, 0007 one-command run). Map: [Wayfinder Map #1](https://github.com/PSergio984/social_media_studio/issues/1).
