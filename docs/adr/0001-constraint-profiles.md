# Constraint profiles per platform

We enforce publication rules in code, not hope: each platform has a Constraint Profile (`maxLength`, `maxHashtags`, `allowedTones`) and the validator blocks a Variant before review with an error that names the broken rule (`LENGTH`, `HASHTAG_COUNT`, `TONE`).

Decided: Discord `maxLength=2000, maxHashtags=5, allowedTones=[casual, neutral]`; MockX (X-style) `280, 2, [punchy, casual]`; MockLinkedIn `3000, 5, [professional, thought-leadership]`. Tone is an explicit field on Variant (`tone`) checked via `tone ∈ allowedTones`; length is `len(content)`; hashtags is count of `#word` tokens. Validation runs on generate and on edit while status is `draft`.

Rejected: AI-driven tone detection for MVP (non-deterministic, not graded); single global threshold (loses platform differentiation the grade checks).

Consequences: `app/core/constraint_profiles.py` holds profiles as data; `validate(variant, profile)` is the single gate, and `EVIDENCE.md` proves each rule with a blocked-variant transcript. Adding a new platform is adding one profile entry, not branching logic.
