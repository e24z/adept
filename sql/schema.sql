CREATE TABLE
    problems (
        title_slug TEXT PRIMARY KEY,
        frontend_id TEXT,
        difficulty TEXT CHECK (difficulty IN ('EASY', 'MEDIUM', 'HARD')),
        is_paid_only INTEGER CHECK (is_paid_only in (0, 1))
    );

CREATE TABLE
    topics (
        tag_slug TEXT,
        title_slug TEXT,
        PRIMARY KEY (title_slug, tag_slug),
        FOREIGN KEY (title_slug) REFERENCES problems (title_slug)
    );

CREATE TABLE
    users (
        user_id TEXT PRIMARY KEY,
        login TEXT,
        name TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    );

CREATE TABLE
    cards (
        card_id INTEGER PRIMARY KEY,
        title_slug TEXT NOT NULL,
        user_id TEXT NOT NULL,
        state INTEGER NOT NULL,
        step INTEGER,
        stability REAL,
        difficulty_srs REAL,
        due TEXT NOT NULL,
        last_review TEXT,
        FOREIGN KEY (title_slug) REFERENCES problems (title_slug),
        FOREIGN KEY (user_id) REFERENCES users (user_id)
    );

CREATE TABLE
    reviews (
        review_id INTEGER PRIMARY KEY AUTOINCREMENT,
        card_id INTEGER NOT NULL,
        user_id TEXT NOT NULL,
        rating INTEGER NOT NULL,
        review_datetime TEXT NOT NULL,
        FOREIGN KEY (card_id) REFERENCES cards (card_id),
        FOREIGN KEY (user_id) REFERENCES users (user_id)
    );

CREATE INDEX idx_cards_user ON cards (user_id);

CREATE UNIQUE INDEX idx_cards_user_problem ON cards (user_id, title_slug);

CREATE INDEX idx_reviews_card ON reviews (card_id);

CREATE INDEX idx_reviews_user_time ON reviews (user_id, review_datetime);