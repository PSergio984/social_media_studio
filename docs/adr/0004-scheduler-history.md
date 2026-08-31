# Idempotent durable scheduler and publish history

Poll due Slots, publish once per Slot via `SocialPublisher`, record every attempt, survive restarts without duplicates (Probes 4–5).

Decided: One `AsyncIOScheduler` polling job `poll_due_slots` with `interval` 10s, `id=poll-due`, `coalesce=True`, `max_instances=1`, `misfire_grace_time=300`, backed by `SQLAlchemyJobStore(url='sqlite:///./app.db')` sharing the domain DB (so jobs survive restart). The poller runs `SELECT id FROM slots WHERE status='pending' AND scheduledAt <= :now ORDER BY scheduledAt` then for each claims atomically `UPDATE slots SET status='pending' WHERE id=:id AND status='pending'` (no-op if already claimed), computes `idempotencyKey=sha256(variantId+':'+slotId)`, checks `publish_attempts` for existing success (skip if `UNIQUE` hit), then `get_publisher(variant.platform).publish(variant, slot, idempotencyKey)` and on return inserts `publish_attempts` (`success`/`failure`, `liveUrl`, `responseJson`) and updates `slots.status='published'` + `variants.status='published'` on success. Crash-mid-batch: restarted worker re-polls `pending` only; already `published` Slots are skipped and DB UNIQUE prevents duplicate `publish_attempts` even if `coalesce`/`max_instances` were bypassed.

History: `GET /publish/history?variantId=&slotId=&platform=` returns `[{id, idempotencyKey, slotId, variantId, platform, attemptAt, result, liveUrl, responseJson}]` ordered by `attemptAt` desc; `liveUrl` is Discord `discord://message/{id}` (when `?wait=true`) or `mock://{platform}/{variantId}/{slotId}`. EVIDENCE.md proves Probe 5 by stopping worker mid-batch, restarting, then `SELECT * FROM publish_attempts WHERE slotId=:id` showing exactly one `success`.

Rejected: One APScheduler `date` job per Slot (creates N rows in `apscheduler_jobs`, harder to list Crash-resume test harness; polling keeps one job and reuses domain table).

Consequences: `app/scheduler/scheduler.py` owns scheduler creation and poller; history route is thin DB read. Probe 4 live URL and Probe 5 duplicate guard are both covered by same history table.
