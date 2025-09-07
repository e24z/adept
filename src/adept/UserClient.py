from pydantic import BaseModel
import sqlite3
from pathlib import Path
from fsrs import Card
from datetime import datetime, timedelta, timezone

script_dir = Path(__file__).resolve().parent
repo_root = script_dir.parents[1]  # Go up 1 level: adept -> src -> repo_root
DB = repo_root / "data" / "adept.db"


class UserClient(BaseModel):
    @staticmethod
    def create_user(github_id: str, github_login: str, github_avatar_url: str = None):
        with sqlite3.connect(DB) as conn:
            cur = conn.cursor()

            user_id = f"github_{github_id}"
            cur.execute(
                "INSERT OR IGNORE INTO users (user_id, github_id, github_login, github_avatar_url) VALUES (?, ?, ?, ?)",
                (user_id, github_id, github_login, github_avatar_url),
            )

            cur.execute("SELECT topic, unlock_order FROM topics ORDER BY unlock_order")
            topics = cur.fetchall()

            for topic, unlock_order in topics:
                is_unlocked = 1 if unlock_order == 1 else 0
                cur.execute(
                    "INSERT OR IGNORE INTO topic_progress (user_id, topic, is_unlocked) VALUES (?, ?, ?)",
                    (user_id, topic, is_unlocked),
                )

            cur.execute(
                "SELECT p.title_slug FROM problems p INNER JOIN topic_progress tp ON p.topic = tp.topic WHERE tp.user_id = ? AND tp.is_unlocked = 1",
                (user_id,),
            )

            problems = cur.fetchall()

            cards = []

            for index, (title_slug,) in enumerate(problems):
                card = Card()
                due_offset = timedelta(days=index // 2)
                due_date = datetime.now(timezone.utc) + due_offset

                cards.append(
                    (
                        title_slug,
                        user_id,
                        card.step,
                        card.stability,
                        card.difficulty,
                        due_date.replace(tzinfo=None).isoformat(),
                        card.last_review,
                    )
                )

            conn.executemany(
                "INSERT OR IGNORE INTO cards (title_slug, user_id, step, stability, difficulty, due, last_review) VALUES (?, ?, ?, ?, ?, ?, ?)",
                cards,
            )

    @staticmethod
    def fetch_due_queue(user_id: str):
        with sqlite3.connect(DB) as conn:
            # Ensure rows are returned as mapping objects so we can index by column name
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()

            now_utc = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
            cur.execute(
                "SELECT p.title, p.title_slug FROM problems p INNER JOIN cards c on p.title_slug = c.title_slug WHERE c.user_id = ? AND c.due <= ? ORDER BY c.due",
                (user_id, now_utc),
            )

            # want to return a dict, from a row factory, relying on indexing to delineate titles/slugs isn't secure.

            problems = cur.fetchall()

            due_queue = []

            for problem in problems:
                due_queue.append(
                    {"title": problem["title"], "title_slug": problem["title_slug"]}
                )

            return due_queue
