# Research: Discord Webhook + APScheduler Persistence

**Ticket:** [Research: Discord webhook delivery and APScheduler persistence](https://github.com/PSergio984/social_media_studio/issues/6) (wayfinder:research, AFK)
**Branch:** `research/discord-apscheduler`
**Date:** 2026-08-31
**Sources:** [Discord Webhook docs](https://discord.com/developers/docs/resources/webhook#execute-webhook) · [APScheduler User Guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html)

## Decision this unblocks

Provisioning the real adapter (ticket 7) and designing the durable scheduler/history (ticket 5). Facts below feed the `SocialPublisher` interface (ticket 3) and idempotency guard.

---

## 1. Discord Webhook Delivery (free, safe target per Brief §2)

### What it is
Incoming Webhooks post messages to a channel without a bot user or OAuth. Create in Discord: Channel Settings → Integrations → Webhooks → New Webhook → Copy URL.

### Endpoint
```
POST https://discord.com/api/webhooks/{webhook.id}/{webhook.token}
POST https://discord.com/api/webhooks/{webhook.id}/{webhook.token}?wait=true
POST https://discord.com/api/webhooks/{webhook.id}/{webhook.token}?thread_id={thread.id}
```
- Query `wait` (boolean): when `true` (default in some clients, but docs say default true) server waits and returns the created `Message` object with `id`. **Use `?wait=true` to capture `liveUrl` / `messageId` for `publish_attempts.liveUrl`.** When `false`, 204 No Content on success, no id.
- Also supports `thread_id` for forums.

### Payload (JSON)
```json
{
  "content": "hello from studio — at most 2000 chars",
  "username": "Social Studio (optional override)",
  "avatar_url": "https://... (optional)",
  "embeds": [{ "title": "...", "description": "..." }],
  "allowed_mentions": { "parse": [] }
}
```
- `content` max **2000 characters** (not 4096 as Telegram). Oversize → 400. Our validator must cap per Discord profile at 2000, not Telegram's limit.
- Embeds: 6000 total chars, 10 per message. For MVP, plain `content` is enough; mocks can store embeds as JSON.

### Response
- With `?wait=true`: `200 OK` + `Message` JSON `{ id, channel_id, content, ... }`. Build Discord message URL: `https://discord.com/channels/{guild.id}/{channel.id}/{message.id}` if guild context needed, but webhook response gives enough to prove delivery (store `responseJson`).
- Without: `204 No Content`.

### Rate limits & errors
- Per-webhook rate limit: **5 requests / 2 seconds** (429 with `retry_after`). Scheduler must not burst >5 in 2s; coalesce or stagger.
- 404 if webhook deleted, 400 if `content` empty or too long.
- No auth header needed — the token in URL is the secret. Keep it in `.env` (`DISCORD_WEBHOOK_URL`), never in git.

### Minimal curl proof (for ticket 7)
```bash
curl -X POST -H "Content-Type: application/json" \
  -d '{"content":"hello from studio"}' \
  "$DISCORD_WEBHOOK_URL?wait=true"
# → {"id":"...","content":"hello from studio", ...}
```

### Why Discord (vs Telegram/Mastodon)
| Target | Auth | POST count | Free |
|--------|------|------------|------|
| Discord webhook | token in URL | 1 | yes, own server |
| Telegram bot | BotFather token + `sendMessage` | 1 | yes, own channel |
| Mastodon | OAuth | 2+ (token + post) | yes but OAuth dance |

Discord wins on simplicity for Python lane; mocks still prove the seam.

---

## 2. APScheduler Persistence (Python lane, §7)

### Why persistence matters
Default `MemoryJobStore` **loses all jobs on restart** — scheduler would forget due slots → silent loss, exactly the Probe 5 failure mode. Brief §7: "APScheduler with a persistent job store, not the default memory store."

### Choosing store & scheduler
From User Guide "Choosing the right scheduler, job store(s)…":
- **Scheduler:** `BackgroundScheduler` (runs in background thread, good for FastAPI sync) vs `AsyncIOScheduler` (**use for FastAPI async** — runs in asyncio event loop, avoids blocking). For FastAPI, prefer `AsyncIOScheduler`.
- **Job store:** `SQLAlchemyJobStore` is recommended when you can choose freely, strong integrity. For SQLite: `SQLAlchemyJobStore(url='sqlite:///jobs.sqlite')` or `'sqlite:///app.db'` sharing app DB. Postgres also works via same class (`postgresql://`). For our SQLite MVP, **share same SQLite file** or separate `jobs.sqlite` — sharing simplifies one-command run.

### Configuring durable scheduler
```python
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.pool import ThreadPoolExecutor
import pytz

jobstores = {
    'default': SQLAlchemyJobStore(url='sqlite:///app.db')  # or sqlite:///jobs.sqlite
}
executors = {
    'default': ThreadPoolExecutor(20),
}
job_defaults = {
    'coalesce': False,          # or True to collapse missed runs into one (see below)
    'max_instances': 1,         # prevent duplicate publish for same job
    'misfire_grace_time': 300,  # seconds: if worker down 5min, still fire missed slot; None = never misfire
}
scheduler = AsyncIOScheduler(
    jobstores=jobstores,
    executors=executors,
    job_defaults=job_defaults,
    timezone=pytz.utc,
)
scheduler.start()
```

`BackgroundScheduler` equivalent for sync:
```python
from apscheduler.schedulers.background import BackgroundScheduler
scheduler = BackgroundScheduler(jobstores=jobstores, executors=executors, job_defaults=job_defaults, timezone=pytz.utc)
```

### Key options (User Guide "Missed job executions and coalescing")
- `misfire_grace_time` (seconds, per-job or global): if scheduler is down and a fire time is missed, scheduler checks grace — if still within grace, it fires; otherwise marks misfired. For idempotent publishing, set **300s (5min)** so crash-mid-batch still resumes; `None` disables misfire detection (always fire). Probe 5 needs grace > restart delay.
- `coalesce` (bool): when True, multiple missed executions collapse into one. For `publish(slot)` where each slot is one post, **coalesce=True** prevents double-send if worker was down for N ticks (rolls N misses into 1). If each slot is a distinct APScheduler job with `date` trigger, coalesce less relevant — but for interval job polling `SELECT pending`, set `coalesce=True` + `max_instances=1`.
- `max_instances` (int): max concurrent executions of same job. For publish, **1** prevents two workers racing same slot. DB UNIQUE on `idempotencyKey` is still the final guard even if `max_instances=1` is bypassed.

### Durable vs our custom slot polling
Two valid patterns:

1. **One APScheduler job per slot** (date trigger): `scheduler.add_job(publish, 'date', run_date=slot.scheduledAt, args=[slotId], id=f"slot-{slotId}", replace_existing=True)`. Persistent store saves each job; restart reloads them. Simple but creates many rows.

2. **Single polling job** (interval, e.g., every 10s): `scheduler.add_job(poll_due_slots, 'interval', seconds=10, id='poll-due', coalesce=True, max_instances=1)`. Polling function does `SELECT ... WHERE scheduledAt <= now() AND status='pending'`, claims row via `UPDATE ... WHERE status='pending'` and publishes. This matches our `slots` table design and is easier to prove crash-resume (Probe 5). **Recommended for MVP** — one job, polls DB.

Either uses same `SQLAlchemyJobStore`; pattern 2 avoids per-slot job explosion and keeps scheduler light.

### SQLite concurrency note
- Enable **WAL mode** (`PRAGMA journal_mode=WAL;`) so reader (polling) and writer (publish attempt) don't block.
- Use `BEGIN IMMEDIATE` / `UPDATE ... WHERE status='pending'` to claim slot atomically — prevents duplicate publish if two workers start.

### What not to do
- Do **not** use `MemoryJobStore` (default) — jobs vanish on restart, Probe 5 fails.
- Do **not** set `misfire_grace_time=None` + `coalesce=False` for polling job — would fire all missed polls rapidly and hammer DB.

---

## 3. Implications for our tickets

- **Ticket 3 (data model):** `publish_attempts.idempotencyKey UNIQUE` is the ultimate idempotency guard, independent of scheduler. APScheduler's `coalesce` + `max_instances=1` is second layer, not replacement.
- **Ticket 5 (scheduler):** Use `AsyncIOScheduler` + `SQLAlchemyJobStore(url='sqlite:///app.db')` + polling interval job. Store scheduler state in same SQLite file as `posts/variants/slots` for one-command run.
- **Ticket 7 (provision):** Discord webhook URL shape validated above; `.env.example` must show placeholder `https://discord.com/api/webhooks/REPLACE_ME`.
- **EVIDENCE.md:** Need to show `jobs.sqlite` or `app.db` persisting after restart (`ls -lh`, `sqlite3 jobs.sqlite "SELECT * FROM apscheduler_jobs"`), plus before/after history counts for Probe 5.

---

## Links
- Discord: https://discord.com/developers/docs/resources/webhook#execute-webhook (wait, thread_id, rate limits) and https://support.discord.com/hc/en-us/articles/228383668-Intro-to-Webhooks (creation)
- APScheduler: https://apscheduler.readthedocs.io/en/3.x/userguide.html#choosing-the-right-scheduler-job-store-s-executor-s-and-trigger-s — job store choice, https://apscheduler.readthedocs.io/en/3.x/userguide.html#missed-job-executions-and-coalescing — misfire/coalesce, https://apscheduler.readthedocs.io/en/3.x/modules/jobstores/sqlalchemy.html — SQLAlchemyJobStore, https://apscheduler.readthedocs.io/en/3.x/modules/schedulers/asyncio.html — AsyncIOScheduler
