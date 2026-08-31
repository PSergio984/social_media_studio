# Data model: posts, variants, slots, publish_attempts

One stored Post is the source of truth; Variants are derived, Slots are scheduled, Publish Attempts are deduplicated by `idempotencyKey`.

Decided: SQLite with 4 tables — `posts(id PK TEXT, sourceUrl TEXT, markdown TEXT NOT NULL, sourceOfTruthHash TEXT, createdAt DATETIME DEFAULT CURRENT_TIMESTAMP)`; `variants(id PK TEXT, postId FK->posts.id, platform TEXT CHECK(...), content TEXT NOT NULL, tone TEXT, status TEXT CHECK(draft,approved,rejected,published) DEFAULT draft, constraintResult JSON, createdAt, updatedAt)`; `slots(id PK TEXT, variantId FK->variants.id, scheduledAt DATETIME NOT NULL, status CHECK(pending,published,failed) DEFAULT pending, createdAt)`; `publish_attempts(id PK TEXT, idempotencyKey TEXT UNIQUE NOT NULL, slotId FK->slots.id, variantId FK->variants.id, platform TEXT, attemptAt DATETIME, result CHECK(success,failure), liveUrl TEXT, responseJson TEXT)`. Indexes on `variants(postId)`, `slots(variantId, scheduledAt, status)`, `publish_attempts(slotId, variantId, idempotencyKey)`. `PRAGMA journal_mode=WAL` and `FOREIGN KEY` enforcement ON. Status transitions `draft→approved|rejected, approved→published` enforced in API (4xx `STATUS` if scheduling `draft`/`rejected`); generation reads only `posts.markdown`.

Rejected: single `campaigns` table (loses per-slot history and idempotency guard); Postgres from day one (heavier for `$0` local run, SQLite suffices and migrates via same SQLAlchemy models).

Consequences: `idempotencyKey = sha256(variantId + ':' + slotId)` UNIQUE is the final duplicate guard independent of scheduler `coalesce`/`max_instances`; `GET /publish/history` joins `publish_attempts`; `.env` holds `DATABASE_URL=sqlite:///./app.db`.
