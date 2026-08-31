# Social Media Studio

One blog post in, a durable multi-platform campaign out. One stored post is the source of truth; each platform gets one variant, validated, approved, then published once per slot through the same adapter seam.

## Language

**Post**:
A blog post ingested as URL or Markdown and stored as the single source of truth for generation.
_Avoid_: Article, blog, content

**Variant**:
One platform-specific version of a Post, with content, tone, platform, and status `draft | approved | rejected | published`.
_Avoid_: Post version, adaptation

**Constraint Profile**:
The per-platform rules a Variant must satisfy — `maxLength`, `maxHashtags`, and allowed `tone` values — enforced by code before review.
_Avoid_: Platform rules, validation profile

**SocialPublisher**:
The single interface through which the app publishes a Variant for a Slot; platform is chosen by config, not code.
_Avoid_: Publisher, adapter (adapter is the implementation)

**Mock Publisher**:
A SocialPublisher that records what it would post to local storage and renders a preview, proving the seam without calling a real platform.
_Avoid_: Fake adapter, stub

**Slot**:
A scheduled time bound to one Variant; one Slot publishes one Variant one time.
_Avoid_: Schedule, time slot (use Slot)

**Publish Attempt**:
The record of one publish try for a Slot + Variant, keyed by `idempotencyKey` (hash of variantId + slotId), with result and live URL.
_Avoid_: Publish log, history entry

**Idempotency Key**:
Unique value per Variant and Slot that lets a retried publish be detected and ignored — one Slot posts once.
_Avoid_: Deduplication key, idempotent key

**Review Workflow**:
The status path `draft → approved | rejected → published`; only `approved` Variants may be scheduled (4xx otherwise).
_Avoid_: Approval flow, moderation
