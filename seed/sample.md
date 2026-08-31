# From Blog Post to Social Campaign: Why Storage Is the Source of Truth

A publishing system survives retries, crashes, and human approval because one stored post feeds every variant. We ingest a blog post as a URL or pasted Markdown, hash it, and store it. All variant generation — for Discord, MockX, and MockLinkedIn — reads only that stored row. No second copy, no bypass.

Each platform has its own constraint profile: Discord allows 2000 characters and 5 hashtags with a casual tone; MockX (X-style) caps at 280 characters and 2 hashtags with a punchy tone; MockLinkedIn stretches to 3000 characters with a professional tone. Validation blocks a bad variant before review and names the broken rule.

A person approves each variant. Only approved variants can be scheduled. The scheduler is durable — it resumes after a crash without duplicate posts — and every attempt is recorded in publish history with an idempotency key. Swap from Discord to a mock, and no business logic changes — the adapter seam holds.

This sample (≈800 chars) is intentionally over the MockX limit if hashtags pile on, so Gate 2 can show a blocked variant before review.
