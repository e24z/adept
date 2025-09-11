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

    @staticmethod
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

    @staticmethod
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

    @staticmethod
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
    def _calculate_topic_progress(user_id: str):
        """
        Check if the next topic should be unlocked based on current topic mastery.
        Only unlocks topics progressively - never re-locks.

        Criteria: 80% of cards in current topic have stability >= 30 days
        """
        with sqlite3.connect(DB) as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()

            # Find the next locked topic (lowest unlock_order that's not unlocked)
            cur.execute(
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

            next_topic_row = cur.fetchone()
            if not next_topic_row:
                return  # All topics already unlocked

            next_topic = next_topic_row["topic"]

            # Find the previous topic (the one we need to check for mastery)
            prev_unlock_order = next_topic_row["unlock_order"] - 1
            if prev_unlock_order < 1:
                return  # First topic should already be unlocked

            cur.execute(
                """
                SELECT t.topic 
                FROM topics t
                WHERE t.unlock_order = ?
            """,
                (prev_unlock_order,),
            )

            prev_topic_row = cur.fetchone()
            if not prev_topic_row:
                return

            prev_topic = prev_topic_row["topic"]

            # Check if previous topic is mastered (80% of cards have stability >= 30 days)
            cur.execute(
                """
                SELECT 
                    COUNT(*) as total_cards,
                    COUNT(CASE WHEN c.stability >= 30 THEN 1 END) as mastered_cards
                FROM problems p
                JOIN cards c ON p.title_slug = c.title_slug
                WHERE p.topic = ? AND c.user_id = ?
            """,
                (prev_topic, user_id),
            )

            mastery_stats = cur.fetchone()

            if mastery_stats["total_cards"] == 0:
                return  # No cards in previous topic

            mastery_percentage = (
                mastery_stats["mastered_cards"] / mastery_stats["total_cards"]
            )

            # Unlock next topic if previous topic is 80% mastered
            if mastery_percentage >= 0.8:
                cur.execute(
                    """
                    UPDATE topic_progress 
                    SET is_unlocked = 1, unlocked_at = ?
                    WHERE user_id = ? AND topic = ?
                """,
                    (datetime.now(timezone.utc).isoformat(), user_id, next_topic),
                )

                # Create cards for the newly unlocked topic
                UserClient._create_cards_for_topic(user_id, next_topic, conn)

                print(
                    f"🎉 Unlocked topic: {next_topic} (previous topic {mastery_percentage:.1%} mastered)"
                )

    @staticmethod
    def _create_cards_for_topic(user_id: str, topic: str, conn):
        """Create cards for all problems in a newly unlocked topic"""
        cur = conn.cursor()

        # Get all problems for this topic
        cur.execute("SELECT title_slug FROM problems WHERE topic = ?", (topic,))
        problems = cur.fetchall()

        cards = []
        for (title_slug,) in problems:
            card = Card()
            due_date = datetime.now(timezone.utc)  # New cards are due immediately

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

        cur.executemany(
            "INSERT OR IGNORE INTO cards (title_slug, user_id, step, stability, difficulty, due, last_review) VALUES (?, ?, ?, ?, ?, ?, ?)",
            cards,
        )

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

        # Check if any new topics should be unlocked
        UserClient._calculate_topic_progress(user_id)

        return updated_card  # Return something useful
