# Post ingestion and source-of-truth invariant

One ingested Post is the single source of truth; all Variant generation reads only the stored markdown (Gate 2).

Decided: `POST /posts` accepts `{sourceUrl?: string, markdown?: string}` — exactly one required else `400 {violatedRule: INGEST, message: 'Provide sourceUrl or markdown'}`. If `sourceUrl` present: allowlist `http://`/`https://` only (else 400), `GET` via `httpx` with `timeout=10s, follow_redirects=2, max 5MB` (else 4xx `FETCH_FAILED`), strip `<script>` tags via regex, trim. Compute `sourceOfTruthHash = sha256(markdown)` and store `Post(id, sourceUrl, markdown, sourceOfTruthHash)` in SQLite `posts` (ticket #4). If both `sourceUrl` and `markdown` sent, `markdown` wins (deterministic, avoids double fetch). `POST /posts/{postId}/variants/generate` loads `posts.markdown` for that `postId` only — code enforces `SELECT markdown FROM posts WHERE id=:postId`, never accepts raw body markdown directly — so regenerated Variants cannot bypass storage. Fetch failure or empty markdown → `400` with named rule.

Seed (Gate for Probe 1): `seed/sample.md` (~800-char blog post) + `seed/seed.py` that `POST /posts` with markdown then `POST /posts/{id}/variants/generate` and prints variant ids — proves ingest path via API, not direct DB insert, so `EVIDENCE.md` can show `curl` transcript.

Rejected: Accepting both fields and concatenating (loses single-source invariant); direct DB seeding for Probe 1 (bypasses ingest validation the grade checks).

Consequences: `app/services/ingest.py` owns fetch + sanitize + hash; one-command run (`pip install && uvicorn`) can be proven with `python seed/seed.py` or `curl` from README.
