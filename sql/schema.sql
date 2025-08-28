CREATE TABLE
    problems (
        title_slug TEXT PRIMARY KEY,
        title TEXT,
        frontend_id TEXT,
        difficulty TEXT CHECK (difficulty IN ('EASY', 'MEDIUM', 'HARD')),
        is_paid_only INTEGER NOT NULL CHECK (is_paid_only IN (0, 1))
    );

CREATE TABLE
    cards (
        card_id INTEGER PRIMARY KEY,
        title_slug text NOT NULL,
        state integer,
        step integer,
        stability real,
        difficulty real,
        due TEXT,
        last_review TEXT
    );

create table
    reviews (
        card_id INTEGER,
        rating INTEGER,
        review_datetime TEXT,
        FOREIGN KEY (card_id) REFERENCES cards (card_id)
    );

CREATE TABLE
    topics (
        topic_slug TEXT PRIMARY KEY,
        topic TEXT NOT NULL,
    );

CREATE TABLE
    problem_topics (
        title_slug TEXT NOT NULL,
        topic_slug TEXT NOT NULL,
        PRIMARY KEY (title_slug, topic_slug),
        FOREIGN KEY (title_slug) REFERENCES problems (title_slug) ON DELETE CASCADE,
        FOREIGN KEY (topic_slug) REFERENCES topics (topic_slug) ON DELETE CASCADE
    );