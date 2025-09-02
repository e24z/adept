import sqlite3
from pathlib import Path

from fsrs import Card, ReviewLog, Scheduler

script_dir = Path(__file__).resolve().parent
repo_root = script_dir.parents[2]
db_file = repo_root / "data" / "adept.db"

# read card into program, from db, by id.
# call review_card on it
# write updated card to db.


def review_card(card, rating) -> tuple[Card, ReviewLog]:
    """Reviews a card using the FSRS scheduler and returns the updated card
    and a review log object."""

    scheduler = Scheduler()
    card, review_log = scheduler.review_card(card, rating)
    return (card, review_log)


def load_card(card_id) -> Card:
    """Loads a card from the database and returns an in memory representation
    of it, only containing ID and attributes subject to change."""
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row

    with conn:
        cur = conn.cursor()
        cur.execute("SELECT * from cards WHERE card_id = ?", (card_id,))
        row = cur.fetchone()

    if row is None:
        raise ValueError(f"Card {card_id} not found :(")

    card = Card(
        card_id=card_id,
        step=row["step"],
        stability=row["stability"],
        difficulty=row["difficulty"],
        due=row["due"],
        last_review=row["last_review"],
    )

    return card
