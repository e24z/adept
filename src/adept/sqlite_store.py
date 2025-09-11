# src/adept/sqlite_store.py
import sqlite3
from datetime import datetime, timezone
from typing import Iterable, Optional, List
from pathlib import Path

from adept.store import Store, Card
from adept.dates import to_iso, from_iso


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
        self, user_id: str, card_id: int, grade: int, ts: datetime
    ) -> None:
        """
        Append a review row for this card. (Scheduling updates are separate.)
        """
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)

        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO reviews (card_id, rating, review_datetime, stability_after, difficulty_after)
                VALUES (?, ?, ?, NULL, NULL)
                """,
                (card_id, grade, to_iso(ts)),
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
