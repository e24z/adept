CREATE TABLE
    problems (
        title_slug TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        frontend_id TEXT,
        difficulty TEXT NOT NULL CHECK (difficulty IN ('EASY', 'MEDIUM', 'HARD')),
        is_paid_only INTEGER NOT NULL CHECK (is_paid_only IN (0, 1))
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
        FOREIGN KEY (card_id) REFERENCES cards (card_id) ON DELETE CASCADE
    );

CREATE TABLE
    topics (
        topic_slug TEXT PRIMARY KEY,
        topic TEXT NOT NULL,
        UNIQUE (topic)
    );

CREATE TABLE
    problem_topics (
        title_slug TEXT NOT NULL,
        topic_slug TEXT NOT NULL,
        PRIMARY KEY (title_slug, topic_slug),
        FOREIGN KEY (title_slug) REFERENCES problems (title_slug) ON DELETE CASCADE,
        FOREIGN KEY (topic_slug) REFERENCES topics (topic_slug) ON DELETE CASCADE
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

PRAGMA foreign_keys = ON;

PRAGMA journal_mode = WAL;

CREATE UNIQUE INDEX IF NOT EXISTS ux_cards_user_problem ON cards (user_id, title_slug);

CREATE INDEX IF NOT EXISTS idx_cards_user_due ON cards (user_id, due);

CREATE INDEX IF NOT EXISTS idx_cards_user_title ON cards (user_id, title_slug);

CREATE INDEX IF NOT EXISTS idx_problem_topics_topic ON problem_topics (topic_slug, title_slug);

CREATE INDEX IF NOT EXISTS idx_reviews_card_time ON reviews (card_id, review_datetime);