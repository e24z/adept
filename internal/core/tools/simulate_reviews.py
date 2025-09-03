import sqlite3
import random
from pathlib import Path
from datetime import datetime, timedelta

from fsrs import Card, ReviewLog, Scheduler, Rating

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

    # Convert string datetimes back to datetime objects for FSRS
    due_datetime = datetime.fromisoformat(row["due"]) if row["due"] else datetime.now()
    last_review_datetime = None
    if row["last_review"]:
        last_review_datetime = datetime.fromisoformat(row["last_review"])

    card = Card(
        card_id=card_id,
        step=row["step"],
        stability=row["stability"],
        difficulty=row["difficulty"],
        due=due_datetime,
        last_review=last_review_datetime,
    )

    return card


def store_card(card: Card, verbose: bool = False) -> str | None:
    """Stores an updated card into the database by matching card ID and
    updating changed columns."""

    conn = sqlite3.connect(db_file)

    with conn:
        cur = conn.cursor()

        # Handle None values for NOT NULL fields
        step_value = card.step if card.step is not None else 0
        due_value = (
            card.due.isoformat() if card.due is not None else datetime.now().isoformat()
        )
        last_review_value = (
            card.last_review.isoformat() if card.last_review is not None else None
        )

        cur.execute(
            """
            UPDATE cards 
            SET step=:step, stability=:stability, difficulty=:difficulty, 
            due=:due, last_review=:last_review
            WHERE card_id=:card_id
        """,
            {
                "step": step_value,
                "stability": card.stability,
                "difficulty": card.difficulty,
                "due": due_value,
                "last_review": last_review_value,
                "card_id": card.card_id,
            },
        )

        if verbose:
            return f"Card {card.card_id}: updated all scheduling fields"

    return None


def get_due_cards(current_time=None):
    """Get card IDs that are due for review."""
    if current_time is None:
        current_time = datetime.now()

    conn = sqlite3.connect(db_file)
    with conn:
        cur = conn.cursor()
        # Cards are due if due <= current_time
        cur.execute(
            "SELECT card_id FROM cards WHERE due <= ? ORDER BY due",
            (current_time.isoformat(),),
        )
        return [row[0] for row in cur.fetchall()]


def simulate_rating():
    """Generate a realistic rating (1-4) with bottom-weighted distribution."""
    # Weight toward struggle: 40% rate 1-2, 60% rate 3-4
    weights = [0.25, 0.15, 0.35, 0.25]  # [1, 2, 3, 4]
    return random.choices([1, 2, 3, 4], weights=weights)[0]


def store_review(review_log: ReviewLog):
    """Store a review log in the reviews table."""
    conn = sqlite3.connect(db_file)
    with conn:
        cur = conn.cursor()

        # Handle datetime conversion safely
        review_time = review_log.review_datetime
        if hasattr(review_time, "isoformat"):
            review_time_str = review_time.isoformat()
        else:
            review_time_str = str(review_time)

        cur.execute(
            """
            INSERT INTO reviews (card_id, rating, review_datetime)
            VALUES (?, ?, ?)
        """,
            (
                review_log.card_id,
                review_log.rating,
                review_time_str,
            ),
        )


def simulate_daily_session(num_problems, current_time, verbose=False):
    """Simulate a single day's study session."""
    due_cards = get_due_cards(current_time)

    if not due_cards:
        if verbose:
            print(f"No cards due on {current_time.date()}")
        return 0

    # Pick random subset of due cards (or all if fewer than requested)
    problems_to_review = random.sample(due_cards, min(num_problems, len(due_cards)))

    reviews_completed = 0
    for card_id in problems_to_review:
        card = load_card(card_id)
        rating = simulate_rating()
        updated_card, review_log = review_card(card, rating)
        store_card(updated_card)
        store_review(review_log)
        reviews_completed += 1

        if verbose:
            print(f"Reviewed card {card_id}, rated {rating}")

    return reviews_completed


def simulate_study_period(weeks=8, verbose=False):
    """Simulate a realistic study period with 3-5 problems, 3-5 days per week."""
    current_time = datetime.now()
    total_reviews = 0

    for week in range(weeks):
        # 3-5 study days per week
        study_days = random.randint(3, 5)
        week_reviews = 0

        for day in range(7):
            if day < study_days:  # Study this day
                # 3-5 problems per day
                problems_today = random.randint(3, 5)
                day_reviews = simulate_daily_session(
                    problems_today, current_time, verbose
                )
                week_reviews += day_reviews
                total_reviews += day_reviews

            # Advance to next day
            current_time += timedelta(days=1)

        if verbose:
            print(f"Week {week + 1}: {week_reviews} reviews")

    if verbose:
        print(f"\nTotal reviews over {weeks} weeks: {total_reviews}")

    return total_reviews


def analyze_difficulty_trend():
    """Analyze if average difficulty of due cards decreases over time."""
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row

    with conn:
        cur = conn.cursor()
        # Get average difficulty of cards that have been reviewed
        cur.execute("""
            SELECT 
                c.difficulty,
                COUNT(*) as review_count,
                AVG(CAST(c.difficulty as REAL)) as avg_difficulty
            FROM cards c 
            JOIN reviews r ON c.card_id = r.card_id
            WHERE c.difficulty IS NOT NULL
            GROUP BY c.difficulty
            ORDER BY c.difficulty
        """)

        results = cur.fetchall()
        if results:
            print("Difficulty distribution of reviewed cards:")
            for row in results:
                print(f"Difficulty {row['difficulty']}: {row['review_count']} reviews")


if __name__ == "__main__":
    print("Starting review simulation...")
    total_reviews = simulate_study_period(weeks=4, verbose=True)
    print(f"\nSimulation complete! Generated {total_reviews} reviews.")
    print("\nAnalyzing results...")
    analyze_difficulty_trend()
