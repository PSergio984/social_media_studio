# SocialPublisher interface and mock preview contract

The app must publish through one seam; a new platform is a new adapter, not a rewrite (Probe 6). Idempotency is enforced outside the adapter by the DB UNIQUE on `idempotencyKey`.

Decided: `SocialPublisher` is a Python `Protocol` with `async def publish(self, *, variant: Variant, slot: Slot, idempotency_key: str) -> PublishResult` where `PublishResult = { success: bool, liveUrl: str | None, error: str | None, providerResponse: dict }`. The service resolves `get_publisher(platform)` from `PUBLISHER_MAP = {"discord": DiscordPublisher, "mock_x": MockXPublisher, "mock_linkedin": MockLinkedInPublisher}` driven by `PLATFORM_PUBLISHER` env/config; no `if platform ==` in business logic. Mocks record to `publish_attempts` + local preview store and return `liveUrl = mock://{platform}/{variantId}/{slotId}`; `GET /publish/history` serves both. Discord does `POST {DISCORD_WEBHOOK_URL}?wait=true` with `{content: variant.content, username: "Social Studio"}` and returns `liveUrl` from Discord Message `id`. Adapter is pure POST; caller handles idempotency guard.

Rejected: idempotency inside adapter (duplicates logic per adapter); separate code paths per platform (breaks Probe 6 swap).

Consequences: Adding a platform means add one class + one map entry; swap is config-only, proven in EVIDENCE.md by publishing same campaign through `mock_x` vs `discord` with zero line change outside `app/publishers/`.
