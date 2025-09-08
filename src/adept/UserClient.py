from pydantic import BaseModel
import sqlite3
from pathlib import Path
from fsrs import Card, Scheduler, Rating, ReviewLog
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
                        due_date.isoformat(),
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

    def _load_card(card_id: int) -> tuple[Card, str]:
        with sqlite3.connect(DB) as conn:
            cur = conn.cursor()
            conn.row_factory = sqlite3.Row

            cur.execute(
                "select * from cards where card_id = ?",
                (card_id,),
            )

            row = cur.fetchone()

            if not row:
                raise ValueError(f"Card {card_id} not found")

            if row["due"] and row["last_review"]:
                due_date = datetime.fromisoformat(row["due"])
                last_review_date = (
                    datetime.fromisoformat(row["last_review"])
                    if row["last_review"]
                    else None
                )
            else:
                raise ValueError("Card dates missing :p")

            card = Card(
                card_id=card_id,
                state=row["state"],
                step=row["step"],
                stability=row["stability"],
                difficulty=row["difficulty"],
                due=due_date,
                last_review=last_review_date,
            )

            return card, row["user_id"]

    def _store_card(card: Card, verbose: bool = False):
        with sqlite3.connect(DB) as conn:
            cur = conn.cursor()

            # Convert datetime objects to ISO strings for storage
            due_str = card.due.isoformat() if card.due else None
            last_review_str = card.last_review.isoformat() if card.last_review else None

            cur.execute(
                """
            UPDATE cards 
            SET step=?, stability=?, difficulty=?, 
            due=?, last_review=?
            WHERE card_id=?
        """,
                (
                    card.step,
                    card.stability,
                    card.difficulty,
                    due_str,
                    last_review_str,
                    card.card_id,
                ),
            )

            if cur.rowcount == 0:
                raise ValueError(f"Card with ID {card.card_id} not found")

            if verbose:
                return f"Card {card.card_id}: updated all scheduling fields"

        return None

    def _store_review(card: Card, review_log: ReviewLog):
        """
        Appends a review log into the database using an updated card and a
        review log object.
        """

        with sqlite3.connect(DB) as conn:
            cur = conn.cursor()

            review_datetime_str = (
                review_log.review_datetime.isoformat()
                if review_log.review_datetime
                else None
            )

            cur.execute(
                """
                INSERT INTO reviews (card_id, rating, review_datetime, stability_after, difficulty_after) 
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    card.card_id,
                    review_log.rating,
                    review_datetime_str,
                    card.stability,
                    card.difficulty,
                ),
            )

            # Return the review_id for potential future use
            return cur.lastrowid

    @staticmethod
    def review_card(card_id: int, user_id: str, rating: Rating):  # load the card
        # pass into scheduler with rating
        # store updated card in db, append to reviews

        scheduler = Scheduler()

        card, card_user_id = UserClient._load_card(card_id)

        # Validate card belongs to user
        if card_user_id != user_id:
            raise ValueError(f"Card {card_id} does not belong to user {user_id}")

        # Validate card is due (optional - you mentioned wanting this)
        # TODO: Add due date validation if desired

        updated_card, review_log = scheduler.review_card(card, rating)

        UserClient._store_card(updated_card)

        UserClient._store_review(
            updated_card, review_log
        )  # Fixed: use updated_card not card

        return updated_card  # Return something useful
