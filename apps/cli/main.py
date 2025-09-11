# apps/cli/main.py
import json
import os
from pathlib import Path
import typer
from datetime import datetime, timezone
from typing import Optional

from adept.sqlite_store import SqliteStore
from fsrs import Rating, Scheduler

app = typer.Typer(help="Adept CLI")

# Reuse one scheduler instance for the session
SCHED = Scheduler()


def _load_config():
    """Load config from ~/.adept/config.json if exists."""
    config_path = Path.home() / ".adept" / "config.json"
    if config_path.exists():
        with open(config_path, "r") as f:
            return json.load(f)
    return {}


def _get_default_user_id():
    """Get default user_id from config or env, error if none."""
    config = _load_config()
    user_id = config.get("default_user_id") or os.getenv("ADEPT_USER_ID")
    if not user_id:
        typer.echo(
            "❌ No user configured. Run 'adept config --default-user-id <id>' first."
        )
        raise typer.Exit(1)
    return user_id


def _now_utc():
    return datetime.now(timezone.utc)


def _map_grade(n: int) -> Rating:
    try:
        return {1: Rating.Again, 2: Rating.Hard, 3: Rating.Good, 4: Rating.Easy}[n]
    except KeyError:
        raise typer.BadParameter("Grade must be 1, 2, 3, or 4.")


@app.command()
def config(
    default_user_id: str = typer.Option(None, help="Set default user ID"),
):
    """
    Manage CLI config (stored in ~/.adept/config.json).
    """
    config_path = Path.home() / ".adept" / "config.json"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config = _load_config()

    if default_user_id:
        config["default_user_id"] = default_user_id
        with open(config_path, "w") as f:
            json.dump(config, f, indent=2)
        typer.echo(f"✅ Set default user_id to '{default_user_id}'")
    else:
        typer.echo(f"Current config: {config}")


@app.command()
def clear(
    user_id: str = typer.Option(
        None,
        "--user-id",
        "-u",
        help="User ID to clear data for (uses config if not set)",
    ),
    confirm: bool = typer.Option(
        False, "--yes", help="Confirm deletion without prompt"
    ),
):
    """
    Clear all user-scoped data (cards, reviews, topic_progress) for the given user.
    """
    if not user_id:
        user_id = _get_default_user_id()
    if not confirm:
        if not typer.confirm(
            f"Delete all data for user '{user_id}'? This cannot be undone."
        ):
            raise typer.Abort()

    store = SqliteStore()
    with store._conn() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM reviews WHERE card_id IN (SELECT card_id FROM cards WHERE user_id = ?)",
            (user_id,),
        )
        cursor.execute("DELETE FROM cards WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM topic_progress WHERE user_id = ?", (user_id,))
        # Keep user in users table for simplicity

    typer.echo(f"✅ Cleared data for user '{user_id}'")


@app.command()
def status(
    user_id: str = typer.Option(
        None,
        "--user-id",
        "-u",
        help="User ID for this session (uses config if not set)",
    ),
    limit: int = typer.Option(10, help="How many upcoming due cards to show"),
    all_cards: bool = typer.Option(False, "--all", help="Show all cards, not just due"),
):
    """
    Show how many cards are due now and preview a few.
    """
    if not user_id:
        user_id = _get_default_user_id()
    store = SqliteStore()
    store.ensure_profile(user_id)
    store.ensure_initial_cards(user_id)
    now = _now_utc()
    if all_cards:
        # Get all cards, sorted by due
        from adept.store import Card
        from adept.dates import from_iso

        with store._conn() as conn:
            rows = conn.execute(
                """
                SELECT card_id, user_id, title_slug, step, stability, difficulty, due, last_review
                FROM cards
                WHERE user_id = ?
                ORDER BY due ASC
                """,
                (user_id,),
            ).fetchall()
        cards = []
        for r in rows:
            cards.append(
                Card(
                    card_id=r["card_id"],
                    user_id=r["user_id"],
                    title_slug=r["title_slug"],
                    step=int(r["step"]) if r["step"] is not None else 0,
                    stability=float(r["stability"] or 0.0),
                    difficulty=float(r["difficulty"] or 5.0),
                    due=from_iso(r["due"]),
                    last_review=from_iso(r["last_review"])
                    if r["last_review"]
                    else None,
                )
            )
        typer.echo(f"All cards: {len(cards)}")
        for i, c in enumerate(cards[:limit], 1):
            typer.echo(
                f"  {i}. {c.title_slug} (step {c.step}, due {c.due.isoformat()})"
            )
    else:
        due = list(store.get_due_cards(user_id, now, limit=999999))
        typer.echo(f"Due now: {len(due)}")
        if due:
            typer.echo("Next up:")
            for c in due[:limit]:
                typer.echo(
                    f"  - {c.title_slug} (step {c.step}, due {c.due.isoformat()})"
                )


@app.command()
def review(
    user_id: str = typer.Option(
        None,
        "--user-id",
        "-u",
        help="User ID for this session (uses config if not set)",
    ),
):
    """
    Review one due card using FSRS. Pulls the next card, asks for a grade (1..4),
    runs the scheduler, writes the review row, and updates the card schedule.
    """
    if not user_id:
        user_id = _get_default_user_id()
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
    typer.echo(f"\n{card.title_slug}")
    typer.echo(f"Link: https://leetcode.com/problems/{card.title_slug}/")
    typer.echo("(grade 1..4)")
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
    store.check_topic_progress(user_id)

    typer.echo("✅ Saved review (FSRS).")


def main():
    """Entry point for the CLI application."""
    app()


if __name__ == "__main__":
    app()
