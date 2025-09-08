CREATE TABLE
    topics (
        topic TEXT NOT NULL,
        unlock_order INTEGER NOT NULL,
        UNIQUE (topic)
    );
    
CREATE TABLE
    users (
        user_id TEXT PRIMARY KEY,
        github_id TEXT UNIQUE,
        github_login TEXT,
        github_avatar_url TEXT,
        created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
        updated_at TEXT
    );

CREATE TABLE
    topic_progress (
        user_id TEXT,
        topic TEXT,
        is_unlocked INTEGER DEFAULT 0,
        progress_score REAL,
        unlocked_at TEXT,
        PRIMARY KEY (user_id, topic),
        FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE,
        FOREIGN KEY (topic) REFERENCES topics (topic)
    );

CREATE TABLE
    problems (
        title_slug TEXT PRIMARY KEY,
        topic TEXT NOT NULL,
        title TEXT NOT NULL,
        frontend_id TEXT,
        difficulty TEXT NOT NULL CHECK (difficulty IN ('EASY', 'MEDIUM', 'HARD')),
        is_paid_only INTEGER NOT NULL CHECK (is_paid_only IN (0, 1)),
        FOREIGN KEY (topic) REFERENCES topics (topic)
    );

CREATE TABLE
    cards (
        card_id INTEGER PRIMARY KEY,
        title_slug TEXT NOT NULL,
        user_id TEXT NOT NULL,
        step INTEGER NOT NULL DEFAULT 0,
        stability REAL,
        difficulty REAL,
        due TEXT NOT NULL,
        last_review TEXT,
        FOREIGN KEY (title_slug) REFERENCES problems (title_slug) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
    );

CREATE TABLE
    reviews (
        review_id INTEGER PRIMARY KEY AUTOINCREMENT,
        card_id INTEGER NOT NULL,
        rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 4),
        review_datetime TEXT NOT NULL,
        stability_after REAL,
        difficulty_after REAL,
        FOREIGN KEY (card_id) REFERENCES cards (card_id) ON DELETE CASCADE
    );

PRAGMA foreign_keys = ON;

PRAGMA journal_mode = WAL;

CREATE UNIQUE INDEX IF NOT EXISTS ux_cards_user_problem ON cards (user_id, title_slug);

CREATE INDEX IF NOT EXISTS idx_cards_user_due ON cards (user_id, due);

CREATE INDEX IF NOT EXISTS idx_reviews_card_time ON reviews (card_id, review_datetime);

CREATE INDEX IF NOT EXISTS idx_problems_topic ON problems (topic);