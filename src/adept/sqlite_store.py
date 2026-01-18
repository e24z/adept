# src/adept/sqlite_store.py
import sqlite3
import json
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional, List, Any
from pathlib import Path
from dataclasses import dataclass

from adept.store import Store, Card
from adept.dates import to_iso, from_iso
from fsrs import Card as FSRSCard


# Schema definition embedded for auto-creation
_SCHEMA = """
CREATE TABLE IF NOT EXISTS topics (
    topic TEXT NOT NULL,
    unlock_order INTEGER NOT NULL,
    UNIQUE (topic)
);

CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    github_id TEXT UNIQUE,
    github_login TEXT,
    github_avatar_url TEXT,
    created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS topic_progress (
    user_id TEXT,
    topic TEXT,
    is_unlocked INTEGER DEFAULT 0,
    progress_score REAL,
    unlocked_at TEXT,
    PRIMARY KEY (user_id, topic),
    FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE,
    FOREIGN KEY (topic) REFERENCES topics (topic)
);

CREATE TABLE IF NOT EXISTS problems (
    title_slug TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    title TEXT NOT NULL,
    frontend_id TEXT,
    difficulty TEXT NOT NULL CHECK (difficulty IN ('EASY', 'MEDIUM', 'HARD')),
    is_paid_only INTEGER NOT NULL CHECK (is_paid_only IN (0, 1)),
    FOREIGN KEY (topic) REFERENCES topics (topic)
);

CREATE TABLE IF NOT EXISTS cards (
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

CREATE TABLE IF NOT EXISTS reviews (
    review_id INTEGER PRIMARY KEY AUTOINCREMENT,
    card_id INTEGER NOT NULL,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 4),
    review_datetime TEXT NOT NULL,
    stability_after REAL,
    difficulty_after REAL,
    FOREIGN KEY (card_id) REFERENCES cards (card_id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_cards_user_problem ON cards (user_id, title_slug);
CREATE INDEX IF NOT EXISTS idx_cards_user_due ON cards (user_id, due);
CREATE INDEX IF NOT EXISTS idx_reviews_card_time ON reviews (card_id, review_datetime);
CREATE INDEX IF NOT EXISTS idx_problems_topic ON problems (topic);
"""


def _default_db_path() -> Path:
    """Return ~/.adept/adept.db as the default database location."""
    return Path.home() / ".adept" / "adept.db"


def _find_data_dir() -> Path:
    """Find the data directory containing topics.json and problems.json."""
    # First check package data (installed via pip)
    pkg_dir = Path(__file__).resolve().parent

    # Walk up to find repo root (for development)
    root = pkg_dir
    while root != root.parent:
        data_dir = root / "data"
        if (data_dir / "topics.json").exists():
            return data_dir
        root = root.parent

    raise RuntimeError(
        "Could not find data directory with topics.json and problems.json. "
        "Make sure you're running from the repo or have installed the package correctly."
    )


@dataclass
class ReviewRow:
    """Row returned by get_recent_reviews()."""

    review_datetime: datetime
    title: str
    topic: str
    difficulty: str
    rating: int
    stability_after: float
    difficulty_after: float


@dataclass
class TopicProgressRow:
    """Row returned by get_topic_progress()."""

    topic: str
    unlock_order: int
    is_unlocked: bool
    unlocked_at: Optional[datetime]
    total_cards: int
    mastered_cards: int


@dataclass
class CardWithProblem:
    """Card with associated problem info for display."""

    card_id: int
    title_slug: str
    title: str
    topic: str
    difficulty: str
    step: int
    stability: float
    due: datetime


class SqliteStore(Store):
    def __init__(self, db_path: Optional[str] = None):
        self.db = Path(db_path) if db_path else _default_db_path()
        self._initialized = False
        self._ensure_db()

    def _ensure_db(self) -> None:
        """Create database and seed data if it doesn't exist."""
        if self._initialized:
            return

        # Create directory if needed
        self.db.parent.mkdir(parents=True, exist_ok=True)

        needs_seed = not self.db.exists()

        with self._conn() as conn:
            # Create schema
            conn.executescript(_SCHEMA)
            conn.execute("PRAGMA journal_mode = WAL")

            if needs_seed:
                self._seed_data(conn)

        self._initialized = True

    def _seed_data(self, conn: sqlite3.Connection) -> None:
        """Seed topics and problems from JSON files."""
        try:
            data_dir = _find_data_dir()
        except RuntimeError:
            # No data dir found - skip seeding, user will need to set up manually
            return

        topics_file = data_dir / "topics.json"
        problems_file = data_dir / "problems.json"

        # Seed topics
        if topics_file.exists():
            with open(topics_file, "r") as f:
                topic_data = json.load(f)

            topics = [
                (topic, idx + 1)
                for idx, topic in enumerate(topic_data["topics"].keys())
            ]
            conn.executemany(
                "INSERT OR IGNORE INTO topics (topic, unlock_order) VALUES (?, ?)",
                topics,
            )

        # Seed problems
        if problems_file.exists() and topics_file.exists():
            with open(problems_file, "r") as f:
                problem_data = json.load(f)
            with open(topics_file, "r") as f:
                topic_data = json.load(f)

            # Build title -> topic lookup
            title_to_topic = {}
            for topic_name, problem_titles in topic_data["topics"].items():
                for problem_title in problem_titles:
                    normalized = (
                        problem_title.lower()
                        .replace(" ", "")
                        .replace("-", "")
                        .replace("(", "")
                        .replace(")", "")
                    )
                    title_to_topic[normalized] = topic_name

            # Extract and insert problems
            questions = problem_data["data"]["favoriteQuestionList"]["questions"]
            problems = []
            for q in questions:
                title = q["title"]
                normalized = (
                    title.lower()
                    .replace(" ", "")
                    .replace("-", "")
                    .replace("(", "")
                    .replace(")", "")
                )
                topic = title_to_topic.get(normalized)
                if not topic:
                    continue  # Skip problems not in our curriculum

                problems.append(
                    (
                        q["titleSlug"],
                        topic,
                        title,
                        q["questionFrontendId"],
                        q["difficulty"],
                        1 if q["paidOnly"] else 0,
                    )
                )

            conn.executemany(
                "INSERT OR IGNORE INTO problems (title_slug, topic, title, frontend_id, difficulty, is_paid_only) VALUES (?, ?, ?, ?, ?, ?)",
                problems,
            )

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
                    f"Unlocked topic: {next_topic} (prev {mastery_percentage:.1%} mastered)"
                )

    # -----------------------
    # Query methods for CLI
    # -----------------------

    def get_recent_reviews(self, user_id: str, limit: int = 20) -> List[ReviewRow]:
        """Get recent reviews for display in the log command."""
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT r.review_datetime, p.title, p.topic, p.difficulty, r.rating, 
                       r.stability_after, r.difficulty_after
                FROM reviews r
                JOIN cards c ON r.card_id = c.card_id
                JOIN problems p ON c.title_slug = p.title_slug
                WHERE c.user_id = ?
                ORDER BY r.review_datetime DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()

        return [
            ReviewRow(
                review_datetime=from_iso(r["review_datetime"]),
                title=r["title"],
                topic=r["topic"],
                difficulty=r["difficulty"],
                rating=r["rating"],
                stability_after=float(r["stability_after"] or 0),
                difficulty_after=float(r["difficulty_after"] or 0),
            )
            for r in rows
        ]

    def get_topic_progress(self, user_id: str) -> List[TopicProgressRow]:
        """Get topic progress for display in the progress command."""
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT t.topic, t.unlock_order, tp.is_unlocked, tp.unlocked_at,
                       COUNT(c.card_id) as total_cards,
                       COUNT(CASE WHEN c.stability >= 21 THEN 1 END) as mastered_cards
                FROM topics t
                LEFT JOIN topic_progress tp ON t.topic = tp.topic AND tp.user_id = ?
                LEFT JOIN problems p ON t.topic = p.topic
                LEFT JOIN cards c ON p.title_slug = c.title_slug AND c.user_id = ?
                GROUP BY t.topic, t.unlock_order, tp.is_unlocked, tp.unlocked_at
                ORDER BY t.unlock_order
                """,
                (user_id, user_id),
            ).fetchall()

        return [
            TopicProgressRow(
                topic=r["topic"],
                unlock_order=r["unlock_order"],
                is_unlocked=bool(r["is_unlocked"]),
                unlocked_at=from_iso(r["unlocked_at"]) if r["unlocked_at"] else None,
                total_cards=r["total_cards"] or 0,
                mastered_cards=r["mastered_cards"] or 0,
            )
            for r in rows
        ]

    def get_all_cards(self, user_id: str, limit: int = 50) -> List[CardWithProblem]:
        """Get all cards with problem info for display in status --all."""
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT c.card_id, c.title_slug, c.step, c.stability, c.due,
                       p.title, p.topic, p.difficulty as prob_difficulty
                FROM cards c
                JOIN problems p ON c.title_slug = p.title_slug
                WHERE c.user_id = ?
                ORDER BY c.due ASC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()

        return [
            CardWithProblem(
                card_id=r["card_id"],
                title_slug=r["title_slug"],
                title=r["title"],
                topic=r["topic"],
                difficulty=r["prob_difficulty"],
                step=r["step"] or 0,
                stability=float(r["stability"] or 0),
                due=from_iso(r["due"]),
            )
            for r in rows
        ]

    def get_due_cards_with_problems(
        self, user_id: str, now: datetime, limit: int = 50
    ) -> List[CardWithProblem]:
        """Get due cards with problem info for display in status command."""
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)

        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT c.card_id, c.title_slug, c.step, c.stability, c.due,
                       p.title, p.topic, p.difficulty as prob_difficulty
                FROM cards c
                JOIN problems p ON c.title_slug = p.title_slug
                WHERE c.user_id = ? AND c.due <= ?
                ORDER BY c.due ASC
                LIMIT ?
                """,
                (user_id, to_iso(now), limit),
            ).fetchall()

        return [
            CardWithProblem(
                card_id=r["card_id"],
                title_slug=r["title_slug"],
                title=r["title"],
                topic=r["topic"],
                difficulty=r["prob_difficulty"],
                step=r["step"] or 0,
                stability=float(r["stability"] or 0),
                due=from_iso(r["due"]),
            )
            for r in rows
        ]

    def get_card_by_slug(self, user_id: str, title_slug: str) -> Optional[Card]:
        """Get a card by its title_slug for the review --card command."""
        with self._conn() as conn:
            r = conn.execute(
                """SELECT card_id, user_id, title_slug, step, stability, difficulty, due, last_review
                FROM cards WHERE user_id = ? AND title_slug = ?""",
                (user_id, title_slug),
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
