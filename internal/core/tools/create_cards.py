import sqlite3
from pathlib import Path
from fsrs import Scheduler, Card, Rating, ReviewLog

script_dir = Path(__file__).resolve().parent
repo_root = script_dir.parents[2]
db_file = repo_root / "data" / "adept.db"

scheduler = Scheduler()

user_id = "test-user"

conn = sqlite3.connect(db_file)

with conn:
    problems = conn.execute("SELECT title_slug FROM problems").fetchall()

    card_data = []
    for (title_slug,) in problems:
        card = Card()
        card_data.append(
            (
                title_slug,
                user_id,
                card.step,
                card.stability,
                card.difficulty,
                card.due,
                card.last_review,
            )
        )

    conn.executemany(
        "INSERT OR IGNORE INTO cards (title_slug, user_id, step, stability, difficulty, due, last_review) VALUES (?, ?, ?, ?, ?, ?, ?)",
        card_data,
    )
