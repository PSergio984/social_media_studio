-- Schema — Decision from #4 (Lock data model)
-- SQLite, WAL, FK ON, UNIQUE idempotencyKey as final guard
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS posts (
    id TEXT PRIMARY KEY,
    sourceUrl TEXT,
    markdown TEXT NOT NULL,
    sourceOfTruthHash TEXT,
    createdAt DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS variants (
    id TEXT PRIMARY KEY,
    postId TEXT NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    platform TEXT NOT NULL CHECK(platform IN ('discord','mock_x','mock_linkedin')),
    content TEXT NOT NULL,
    tone TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('draft','approved','rejected','published')) DEFAULT 'draft',
    constraintResult TEXT, -- JSON: {valid, violatedRule, message}
    createdAt DATETIME DEFAULT CURRENT_TIMESTAMP,
    updatedAt DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_variants_postId ON variants(postId);
CREATE INDEX IF NOT EXISTS idx_variants_platform_status ON variants(platform, status);

CREATE TABLE IF NOT EXISTS slots (
    id TEXT PRIMARY KEY,
    variantId TEXT NOT NULL REFERENCES variants(id) ON DELETE CASCADE,
    scheduledAt DATETIME NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('pending','publishing','published','failed')) DEFAULT 'pending',
    createdAt DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_slots_variantId ON slots(variantId);
CREATE INDEX IF NOT EXISTS idx_slots_scheduledAt_status ON slots(scheduledAt, status);

CREATE TABLE IF NOT EXISTS publish_attempts (
    id TEXT PRIMARY KEY,
    idempotencyKey TEXT NOT NULL UNIQUE,
    slotId TEXT NOT NULL REFERENCES slots(id) ON DELETE CASCADE,
    variantId TEXT NOT NULL REFERENCES variants(id) ON DELETE CASCADE,
    platform TEXT NOT NULL,
    attemptAt DATETIME DEFAULT CURRENT_TIMESTAMP,
    result TEXT NOT NULL CHECK(result IN ('success','failure')),
    liveUrl TEXT,
    responseJson TEXT
);
CREATE INDEX IF NOT EXISTS idx_attempts_slotId ON publish_attempts(slotId);
CREATE INDEX IF NOT EXISTS idx_attempts_variantId ON publish_attempts(variantId);
CREATE INDEX IF NOT EXISTS idx_attempts_idempotencyKey ON publish_attempts(idempotencyKey);

-- Example idempotencyKey generation (app code): sha256(variantId + ':' + slotId)
