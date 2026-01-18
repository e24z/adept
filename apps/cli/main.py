# apps/cli/main.py
"""Adept CLI - Spaced repetition for coding interview prep."""

import json
import os
from pathlib import Path
import typer
from datetime import datetime, timezone
from typing import Optional

from adept.sqlite_store import SqliteStore
from fsrs import Rating, Scheduler

app = typer.Typer(help="Adept - Spaced repetition for coding interview prep")

# Reuse one scheduler instance for the session
SCHED = Scheduler()


def _load_config() -> dict:
    """Load config from ~/.adept/config.json if exists."""
    config_path = Path.home() / ".adept" / "config.json"
    if config_path.exists():
        with open(config_path, "r") as f:
            return json.load(f)
    return {}


def _get_default_user_id() -> str:
    """Get default user_id from config or env, error if none."""
    config = _load_config()
    user_id = config.get("default_user_id") or os.getenv("ADEPT_USER_ID")
    if not user_id:
        typer.echo(
            "No user configured. Run 'adept config --default-user-id <id>' first."
        )
        raise typer.Exit(1)
    return user_id


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _map_grade(n: int) -> Rating:
    try:
        return {1: Rating.Again, 2: Rating.Hard, 3: Rating.Good, 4: Rating.Easy}[n]
    except KeyError:
        raise typer.BadParameter("Grade must be 1, 2, 3, or 4.")


def _get_store() -> SqliteStore:
    """Get a configured SqliteStore instance."""
    return SqliteStore()


@app.command()
def config(
    default_user_id: str = typer.Option(None, help="Set default user ID"),
):
    """
    Manage CLI config (stored in ~/.adept/config.json).
    """
    config_path = Path.home() / ".adept" / "config.json"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    cfg = _load_config()

    if default_user_id:
        cfg["default_user_id"] = default_user_id
        with open(config_path, "w") as f:
            json.dump(cfg, f, indent=2)
        typer.echo(f"Set default user_id to '{default_user_id}'")
    else:
        typer.echo(f"Current config: {cfg}")


@app.command()
def log(
    user_id: str = typer.Option(
        None,
        "--user-id",
        "-u",
        help="User ID for this session (uses config if not set)",
    ),
    limit: int = typer.Option(20, help="How many recent reviews to show"),
):
    """
    Show a table of recent reviews.
    """
    if not user_id:
        user_id = _get_default_user_id()

    store = _get_store()
    reviews = store.get_recent_reviews(user_id, limit=limit)

    if not reviews:
        typer.echo("No reviews yet.")
        return

    typer.echo("Recent Reviews:")
    typer.echo(
        f"{'Date':<19} {'Title':<30} {'Topic':<15} {'Diff':<6} {'Grade':<5} {'Stability':<9} {'Difficulty':<10}"
    )
    typer.echo("-" * 95)

    for r in reviews:
        date_str = r.review_datetime.strftime("%Y-%m-%d %H:%M")
        stability = f"{r.stability_after:.1f}"
        difficulty = f"{r.difficulty_after:.1f}"
        typer.echo(
            f"{date_str:<19} {r.title[:28]:<30} {r.topic[:14]:<15} {r.difficulty:<6} {r.rating:<5} {stability:<9} {difficulty:<10}"
        )


@app.command()
def progress(
    user_id: str = typer.Option(
        None,
        "--user-id",
        "-u",
        help="User ID for this session (uses config if not set)",
    ),
):
    """
    Show topic progress and mastery status.
    """
    if not user_id:
        user_id = _get_default_user_id()

    store = _get_store()
    store.ensure_profile(user_id)
    topic_rows = store.get_topic_progress(user_id)

    typer.echo("Topic Progress:")
    typer.echo(f"{'Topic':<20} {'Unlocked':<8} {'Mastery':<10} {'Unlocked At':<19}")
    typer.echo("-" * 60)

    for r in topic_rows:
        unlocked = "Yes" if r.is_unlocked else "No"
        mastery = f"{r.mastered_cards}/{r.total_cards}" if r.total_cards > 0 else "N/A"
        unlocked_at = (
            r.unlocked_at.strftime("%Y-%m-%d %H:%M") if r.unlocked_at else "N/A"
        )
        typer.echo(f"{r.topic[:19]:<20} {unlocked:<8} {mastery:<10} {unlocked_at:<19}")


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

    store = _get_store()
    with store._conn() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM reviews WHERE card_id IN (SELECT card_id FROM cards WHERE user_id = ?)",
            (user_id,),
        )
        cursor.execute("DELETE FROM cards WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM topic_progress WHERE user_id = ?", (user_id,))

    typer.echo(f"Cleared data for user '{user_id}'")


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

    store = _get_store()
    store.ensure_profile(user_id)
    store.ensure_initial_cards(user_id)
    now = _now_utc()

    if all_cards:
        cards = store.get_all_cards(user_id, limit=limit)
        typer.echo(f"All cards: {len(cards)}")
        typer.echo(
            f"{'#':<3} {'Title':<30} {'Topic':<15} {'Diff':<6} {'Step':<4} {'Stability':<9} {'Due':<19}"
        )
        typer.echo("-" * 90)
        for i, c in enumerate(cards, 1):
            due_str = c.due.strftime("%Y-%m-%d %H:%M") if c.due else "N/A"
            stability = f"{c.stability:.1f}"
            typer.echo(
                f"{i:<3} {c.title[:28]:<30} {c.topic[:14]:<15} {c.difficulty:<6} {c.step:<4} {stability:<9} {due_str:<19}"
            )
    else:
        cards = store.get_due_cards_with_problems(user_id, now, limit=limit)
        typer.echo(f"Due now: {len(cards)}")
        if cards:
            typer.echo("Next up:")
            typer.echo(
                f"{'Title':<30} {'Topic':<15} {'Diff':<6} {'Step':<4} {'Stability':<9} {'Due':<19}"
            )
            typer.echo("-" * 85)
            for c in cards:
                due_str = c.due.strftime("%Y-%m-%d %H:%M") if c.due else "N/A"
                stability = f"{c.stability:.1f}"
                typer.echo(
                    f"{c.title[:28]:<30} {c.topic[:14]:<15} {c.difficulty:<6} {c.step:<4} {stability:<9} {due_str:<19}"
                )


@app.command()
def review(
    user_id: str = typer.Option(
        None,
        "--user-id",
        "-u",
        help="User ID for this session (uses config if not set)",
    ),
    card_slug: str = typer.Option(
        None,
        "--card",
        "-c",
        help="Specific card title_slug to review (if not provided, picks next due)",
    ),
):
    """
    Review one due card using FSRS. Pulls the next card, asks for a grade (1..4),
    runs the scheduler, writes the review row, and updates the card schedule.
    """
    if not user_id:
        user_id = _get_default_user_id()

    store = _get_store()
    store.ensure_profile(user_id)
    store.ensure_initial_cards(user_id)
    now = _now_utc()

    if card_slug:
        card = store.get_card_by_slug(user_id, card_slug)
        if not card:
            typer.echo(f"Card '{card_slug}' not found or not yours.")
            raise typer.Exit(1)
    else:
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

    # Convert to FSRS Card, run scheduler, then extract the results
    from fsrs import Card as FSRSCard, State

    fsrs_card = FSRSCard(
        due=card.due,
        stability=card.stability if card.stability and card.stability > 0 else None,
        difficulty=card.difficulty if card.difficulty and card.difficulty > 0 else None,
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
    card.step = getattr(updated_fsrs_card, "reps", card.step + 1)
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

    typer.echo("Saved review.")


def main():
    """Entry point for the CLI application."""
    app()


if __name__ == "__main__":
    app()
