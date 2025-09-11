# apps/cli/main.py
import typer
from datetime import datetime, timezone
from typing import Optional

from adept.sqlite_store import SqliteStore
from fsrs import Rating, Scheduler

app = typer.Typer(help="Adept CLI")

# Reuse one scheduler instance for the session
SCHED = Scheduler()


def _now_utc():
    return datetime.now(timezone.utc)


def _map_grade(n: int) -> Rating:
    try:
        return {1: Rating.Again, 2: Rating.Hard, 3: Rating.Good, 4: Rating.Easy}[n]
    except KeyError:
        raise typer.BadParameter("Grade must be 1, 2, 3, or 4.")


@app.command()
def status(
    user_id: str = typer.Option(
        "local_enoch", "--user-id", "-u", help="User ID for this session"
    ),
    limit: int = typer.Option(10, help="How many upcoming due cards to show"),
):
    """
    Show how many cards are due now and preview a few.
    """
    store = SqliteStore()
    store.ensure_profile(user_id)
    store.ensure_initial_cards(user_id)
    now = _now_utc()
    due = list(store.get_due_cards(user_id, now, limit=999999))
    typer.echo(f"Due now: {len(due)}")
    if due:
        typer.echo("Next up:")
        for c in due[:limit]:
            typer.echo(f"  - {c.title_slug} (step {c.step}, due {c.due.isoformat()})")


@app.command()
def review(
    user_id: str = typer.Option(
        "local_enoch", "--user-id", "-u", help="User ID for this session"
    ),
):
    """
    Review one due card using FSRS. Pulls the next card, asks for a grade (1..4),
    runs the scheduler, writes the review row, and updates the card schedule.
    """
    store = SqliteStore()
    store.ensure_profile(user_id)
    store.ensure_initial_cards(user_id)
    now = _now_utc()

    # Get the next due card
    due = list(store.get_due_cards(user_id, now, limit=1))
    if not due:
        typer.echo("No cards due.")
        raise typer.Exit(code=0)

    card = due[0]
    typer.echo(f"\n{card.title_slug}\n(grade 1..4)")
    try:
        grade_int = int(input("> ").strip())
        rating = _map_grade(grade_int)
    except Exception as e:
        raise typer.BadParameter(str(e))

    # Run your actual FSRS scheduler.
    # Convert to FSRS Card, run scheduler, then extract the results
    from fsrs import Card as FSRSCard, State

    # Create FSRS card from your card data
    fsrs_card = FSRSCard(
        due=card.due,
        stability=card.stability if card.stability > 0 else None,
        difficulty=card.difficulty if card.difficulty > 0 else None,
        state=State.Learning if card.step == 0 else State.Review,
        last_review=card.last_review,
    )

    updated_fsrs_card, review_log = SCHED.review_card(
        fsrs_card, rating=rating, review_datetime=now
    )

    # Extract the updated values back to your card model
    card.due = updated_fsrs_card.due
    card.stability = updated_fsrs_card.stability or 0.0
    card.difficulty = updated_fsrs_card.difficulty or 0.0
    card.step = getattr(
        updated_fsrs_card, "reps", card.step + 1
    )  # Increment step if reps not available
    card.last_review = now

    # Persist review + schedule changes
    store.record_review(
        user_id=user_id,
        card_id=card.card_id,
        grade=int(rating.value),
        ts=now,
        stability_after=card.stability,
        difficulty_after=card.difficulty,
    )
    store.update_card_schedule(card)

    typer.echo("✅ Saved review (FSRS).")


def main():
    """Entry point for the CLI application."""
    app()


if __name__ == "__main__":
    app()
