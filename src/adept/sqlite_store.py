# src/adept/sqlite_store.py
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional, List
from pathlib import Path

from adept.store import Store, Card
from adept.dates import to_iso, from_iso
from fsrs import Card as FSRSCard


def _project_db() -> Path:
    """
    Find store root (where pyproject.toml lives) and return data/adept.db.
    """
    root = Path(__file__).resolve()
    while root != root.parent:
        if (root / "pyproject.toml").exists():
            return root / "data" / "adept.db"
        root = root.parent
    raise RuntimeError("Could not locate project root (no pyproject.toml found)")


class SqliteStore(Store):
    def __init__(self, db_path: Optional[str] = None):
        self.db = Path(db_path) if db_path else _project_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    # -----------------------
    # Store implementation
    # -----------------------

    def create_user(self, user_id: str, handle: Optional[str] = None) -> None:
        """Create a new user in the users table and set up their initial cards."""

        with self._conn() as conn:
            # Create user record
            conn.execute(
                """
                INSERT INTO users (user_id, github_login, created_at)
                VALUES (?, ?, ?)
                """,
                (user_id, handle, to_iso(datetime.now(timezone.utc))),
            )

            # Set up topic progress (unlock first topic)
            cursor = conn.cursor()
            cursor.execute(
                "SELECT topic, unlock_order FROM topics ORDER BY unlock_order"
            )
            topics = cursor.fetchall()

            for topic, unlock_order in topics:
                is_unlocked = 1 if unlock_order == 1 else 0
                cursor.execute(
                    "INSERT OR IGNORE INTO topic_progress (user_id, topic, is_unlocked) VALUES (?, ?, ?)",
                    (user_id, topic, is_unlocked),
                )

            # Get problems from unlocked topics
            cursor.execute(
                "SELECT p.title_slug FROM problems p INNER JOIN topic_progress tp ON p.topic = tp.topic WHERE tp.user_id = ? AND tp.is_unlocked = 1",
                (user_id,),
            )
            problems = cursor.fetchall()

            # Create cards for unlocked problems
            cards = []
            for index, (title_slug,) in enumerate(problems):
                card = FSRSCard()
                due_offset = timedelta(days=index // 2)
                due_date = datetime.now(timezone.utc) + due_offset

                cards.append(
                    (
                        title_slug,
                        user_id,
                        card.step,
                        card.stability,
                        card.difficulty,
                        to_iso(due_date),
                        None,  # last_review
                    )
                )

            if cards:
                cursor.executemany(
                    "INSERT OR IGNORE INTO cards (title_slug, user_id, step, stability, difficulty, due, last_review) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    cards,
                )

    def unlock_topic(self, user_id: str, topic_slug: str) -> None:
        """Unlock a topic and seed its cards if not already done."""
        with self._conn() as conn:
            cursor = conn.cursor()

            # Mark topic as unlocked
            cursor.execute(
                "UPDATE topic_progress SET is_unlocked = 1, unlocked_at = ? WHERE user_id = ? AND topic = ?",
                (to_iso(datetime.now(timezone.utc)), user_id, topic_slug),
            )

            # Get problems for this topic
            cursor.execute(
                "SELECT title_slug FROM problems WHERE topic = ?", (topic_slug,)
            )
            problems = cursor.fetchall()

            # Create cards for each problem
            cards = []
            for index, (title_slug,) in enumerate(problems):
                card = FSRSCard()
                due_date = datetime.now(timezone.utc)  # New cards due immediately

                cards.append(
                    (
                        title_slug,
                        user_id,
                        card.step,
                        card.stability or 0.01,
                        card.difficulty or 5.0,
                        to_iso(due_date),
                        None,  # last_review
                    )
                )

            if cards:
                cursor.executemany(
                    "INSERT OR IGNORE INTO cards (title_slug, user_id, step, stability, difficulty, due, last_review) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    cards,
                )

    def get_due_cards(
        self, user_id: str, now: datetime, limit: int = 50
    ) -> Iterable[Card]:
        """
        Return cards due at or before 'now' for this user, ordered by due asc.
        """
        # Ensure timezone-aware UTC for comparison
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)

        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT card_id, user_id, title_slug, step, stability, difficulty, due, last_review
                FROM cards
                WHERE user_id = ? AND due <= ?
                ORDER BY due ASC
                LIMIT ?
                """,
                (user_id, to_iso(now), limit),
            ).fetchall()

        cards: List[Card] = []
        for r in rows:
            cards.append(
                Card(
                    card_id=r["card_id"],
                    user_id=r["user_id"],
                    title_slug=r["title_slug"],
                    step=int(r["step"]) if r["step"] is not None else 0,
                    stability=float(r["stability"])
                    if r["stability"] is not None
                    else 0.0,
                    difficulty=float(r["difficulty"])
                    if r["difficulty"] is not None
                    else 0.0,
                    due=from_iso(r["due"]),
                    last_review=from_iso(r["last_review"])
                    if r["last_review"]
                    else None,
                )
            )
        return cards

    def record_review(
        self,
        user_id: str,
        card_id: int,
        grade: int,
        ts: datetime,
        stability_after: Optional[float] = None,
        difficulty_after: Optional[float] = None,
    ) -> None:
        """
        Append a review row for this card with FSRS scheduling data.
        """
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)

        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO reviews (card_id, rating, review_datetime, stability_after, difficulty_after)
                VALUES (?, ?, ?, ?, ?)
                """,
                (card_id, grade, to_iso(ts), stability_after, difficulty_after),
            )

    def update_card_schedule(self, card: Card) -> None:
        """
        Persist scheduling fields back to the card.
        """
        # Normalize times
        due_str = to_iso(card.due) if card.due else None
        last_review_str = to_iso(card.last_review) if card.last_review else None

        with self._conn() as conn:
            conn.execute(
                """
                UPDATE cards
                SET step = ?, stability = ?, difficulty = ?, due = ?, last_review = ?
                WHERE card_id = ? AND user_id = ?
                """,
                (
                    card.step,
                    card.stability,
                    card.difficulty,
                    due_str,
                    last_review_str,
                    card.card_id,
                    card.user_id,
                ),
            )

    def get_card_by_id(self, user_id: str, card_id: int) -> Optional[Card]:
        with self._conn() as conn:
            r = conn.execute(
                """SELECT card_id, user_id, title_slug, step, stability, difficulty, due, last_review
                FROM cards WHERE card_id=? AND user_id=?""",
                (card_id, user_id),
            ).fetchone()
        if not r:
            return None
        return Card(
            card_id=r["card_id"],
            user_id=r["user_id"],
            title_slug=r["title_slug"],
            step=int(r["step"]) if r["step"] is not None else 0,
            stability=float(r["stability"] or 0.0),
            difficulty=float(r["difficulty"] or 5.0),
            due=from_iso(r["due"]),
            last_review=from_iso(r["last_review"]) if r["last_review"] else None,
        )

    def insert_review(
        self, card_id: int, user_id: str, grade: int, ts: datetime
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                """INSERT INTO reviews (card_id, rating, review_datetime, stability_after, difficulty_after)
                VALUES (?, ?, ?, NULL, NULL)""",
                (card_id, grade, to_iso(ts)),
            )

    def ensure_profile(self, user_id: str, handle: Optional[str] = None) -> None:
        """Create user profile if it doesn't exist, with initial topic progress."""
        with self._conn() as conn:
            # Insert user if not exists
            conn.execute(
                """
                INSERT OR IGNORE INTO users (user_id, github_login, created_at)
                VALUES (?, ?, ?)
                """,
                (user_id, handle, to_iso(datetime.now(timezone.utc))),
            )

            # Set up topic progress (unlock first topic)
            cursor = conn.cursor()
            cursor.execute(
                "SELECT topic, unlock_order FROM topics ORDER BY unlock_order"
            )
            topics = cursor.fetchall()

            for topic, unlock_order in topics:
                is_unlocked = 1 if unlock_order == 1 else 0
                cursor.execute(
                    "INSERT OR IGNORE INTO topic_progress (user_id, topic, is_unlocked) VALUES (?, ?, ?)",
                    (user_id, topic, is_unlocked),
                )

    def ensure_initial_cards(self, user_id: str) -> None:
        """Seed initial cards for the first topic if user has no cards."""
        with self._conn() as conn:
            # Check if user has any cards
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM cards WHERE user_id = ?", (user_id,))
            if cursor.fetchone()[0] > 0:
                return  # Already has cards

            # Get problems from first unlocked topic
            cursor.execute(
                "SELECT p.title_slug FROM problems p INNER JOIN topic_progress tp ON p.topic = tp.topic WHERE tp.user_id = ? AND tp.is_unlocked = 1",
                (user_id,),
            )
            problems = cursor.fetchall()

            if not problems:
                return  # No unlocked topics

            # Create cards
            cards = []
            for index, (title_slug,) in enumerate(problems):
                card = FSRSCard()
                due_offset = timedelta(days=index // 2)
                due_date = datetime.now(timezone.utc) + due_offset

                cards.append(
                    (
                        title_slug,
                        user_id,
                        card.step,
                        card.stability or 0.01,
                        card.difficulty or 5.0,
                        to_iso(due_date),
                        None,  # last_review
                    )
                )

            if cards:
                cursor.executemany(
                    "INSERT OR IGNORE INTO cards (title_slug, user_id, step, stability, difficulty, due, last_review) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    cards,
                )

    def check_topic_progress(self, user_id: str) -> None:
        """Check if the next topic should be unlocked based on current topic mastery."""
        with self._conn() as conn:
            cursor = conn.cursor()

            # Find the next locked topic
            cursor.execute(
                """
                SELECT t.topic, t.unlock_order
                FROM topics t
                JOIN topic_progress tp ON t.topic = tp.topic
                WHERE tp.user_id = ? AND tp.is_unlocked = 0
                ORDER BY t.unlock_order
                LIMIT 1
                """,
                (user_id,),
            )

            next_topic_row = cursor.fetchone()
            if not next_topic_row:
                return  # All topics unlocked

            next_topic = next_topic_row[0]
            prev_unlock_order = next_topic_row[1] - 1
            if prev_unlock_order < 1:
                return  # First topic

            # Find prev topic
            cursor.execute(
                "SELECT topic FROM topics WHERE unlock_order = ?",
                (prev_unlock_order,),
            )
            prev_topic_row = cursor.fetchone()
            if not prev_topic_row:
                return
            prev_topic = prev_topic_row[0]

            # Check mastery: 80% of cards with stability >= 21 (days)
            cursor.execute(
                """
                SELECT
                    COUNT(*) as total_cards,
                    COUNT(CASE WHEN c.stability >= 21 THEN 1 END) as mastered_cards
                FROM problems p
                JOIN cards c ON p.title_slug = c.title_slug
                WHERE p.topic = ? AND c.user_id = ?
                """,
                (prev_topic, user_id),
            )

            mastery_stats = cursor.fetchone()
            if mastery_stats[0] == 0:
                return

            mastery_percentage = mastery_stats[1] / mastery_stats[0]
            if mastery_percentage >= 0.8:  # 80%
                # Unlock next topic
                cursor.execute(
                    """
                    UPDATE topic_progress
                    SET is_unlocked = 1, unlocked_at = ?
                    WHERE user_id = ? AND topic = ?
                    """,
                    (to_iso(datetime.now(timezone.utc)), user_id, next_topic),
                )
                # Seed cards for next topic
                self.unlock_topic(user_id, next_topic)
                print(
                    f"🎉 Unlocked topic: {next_topic} (prev {mastery_percentage:.1%} mastered)"
                )
