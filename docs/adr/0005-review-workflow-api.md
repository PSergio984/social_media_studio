# Review workflow API and generation gate

Only `approved` Variants may be scheduled; a rule-breaking Variant is blocked before review with an error that names the rule (Probes 2–3).

Decided: `POST /posts` (ingest — delegates to ticket #9) → `POST /posts/{postId}/variants/generate` reads ONLY `posts.markdown` (source-of-truth invariant), calls hand-written templates per platform (ticket #2), runs `validate_variant` (`LENGTH|HASHTAG_COUNT|TONE`) — if `valid==false` returns `400 {violatedRule, message}` and no Variant is created; else creates Variants with `status=draft`. `PATCH /variants/{id}/approve` transitions `draft→approved`, `PATCH /variants/{id}/reject` → `rejected`, `PATCH /variants/{id}` (edit `content`/`tone`) re-runs `validate_variant` and is allowed only when `status==draft` (else `400 {violatedRule: STATUS}`). `POST /slots` with `{variantId, scheduledAt}` checks `variant.status==approved` else `400 {violatedRule: STATUS, message: 'Only approved variants can be scheduled'}` (Probe 3); on success creates `Slot(status=pending)`. Reads: `GET /variants?postId=&platform=&status=` and `GET /publish/history?...` (ticket #5). Status machine `draft→approved|rejected, approved→published, rejected` terminal is enforced in service layer with `CHECK` constraints (ticket #4) plus code guard.

Rejected: single `PUT /variants/{id}/status` with stringly-typed body (loses explicit approve/reject intent); allowing edit after `approved` (would bypass re-validation gate).

Consequences: `app/api/routes.py` owns FastAPI routers; `EVIDENCE.md` proves Probe 2 via `400 LENGTH` transcript and Probe 3 via `400 STATUS` then `201` after approve.
