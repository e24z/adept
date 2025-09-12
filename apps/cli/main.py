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
    from adept.dates import from_iso
    if not user_id:
        user_id = _get_default_user_id()
    store = SqliteStore()
    with store._conn() as conn:
        rows = conn.execute(
            """
            SELECT r.review_datetime, p.title, p.topic, p.difficulty, r.rating, r.stability_after, r.difficulty_after
            FROM reviews r
            JOIN cards c ON r.card_id = c.card_id
            JOIN problems p ON c.title_slug = p.title_slug
            WHERE c.user_id = ?
            ORDER BY r.review_datetime DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    typer.echo("Recent Reviews:")
    typer.echo(f"{'Date':<19} {'Title':<30} {'Topic':<15} {'Diff':<6} {'Grade':<5} {'Stability':<9} {'Difficulty':<10}")
    typer.echo("-" * 95)
    for r in rows:
        date_str = from_iso(r["review_datetime"]).strftime("%Y-%m-%d %H:%M")
        stability = f"{float(r['stability_after'] or 0):.1f}"
        difficulty = f"{float(r['difficulty_after'] or 0):.1f}"
        typer.echo(f"{date_str:<19} {r['title'][:28]:<30} {r['topic'][:14]:<15} {r['difficulty']:<6} {r['rating']:<5} {stability:<9} {difficulty:<10}")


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
    from adept.dates import from_iso
    if not user_id:
        user_id = _get_default_user_id()
    store = SqliteStore()
    store.ensure_profile(user_id)
    with store._conn() as conn:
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
    typer.echo("Topic Progress:")
    typer.echo(f"{'Topic':<20} {'Unlocked':<8} {'Mastery':<10} {'Unlocked At':<19}")
    typer.echo("-" * 60)
    for r in rows:
        unlocked = "Yes" if r["is_unlocked"] else "No"
        total = r["total_cards"] or 0
        mastered = r["mastered_cards"] or 0
        mastery = f"{mastered}/{total}" if total > 0 else "N/A"
        unlocked_at = from_iso(r["unlocked_at"]).strftime("%Y-%m-%d %H:%M") if r["unlocked_at"] else "N/A"
        typer.echo(f"{r['topic'][:19]:<20} {unlocked:<8} {mastery:<10} {unlocked_at:<19}")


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
    from adept.dates import from_iso, to_iso
    if all_cards:
        # Get all cards with problem details, sorted by due
        with store._conn() as conn:
            rows = conn.execute(
                """
                SELECT c.title_slug, c.step, c.stability, c.due,
                       p.title, p.topic, p.difficulty as prob_difficulty
                FROM cards c
                JOIN problems p ON c.title_slug = p.title_slug
                WHERE c.user_id = ?
                ORDER BY c.due ASC
                """,
                (user_id,),
            ).fetchall()
        typer.echo(f"All cards: {len(rows)}")
        typer.echo(f"{'#':<3} {'Title':<30} {'Topic':<15} {'Diff':<6} {'Step':<4} {'Stability':<9} {'Due':<19}")
        typer.echo("-" * 90)
        for i, r in enumerate(rows[:limit], 1):
            due_dt = from_iso(r["due"])
            due_str = due_dt.strftime("%Y-%m-%d %H:%M") if due_dt else "N/A"
            stability = f"{float(r['stability'] or 0):.1f}"
            typer.echo(f"{i:<3} {r['title'][:28]:<30} {r['topic'][:14]:<15} {r['prob_difficulty']:<6} {r['step'] or 0:<4} {stability:<9} {due_str:<19}")
    else:
        # Get due cards with details
        with store._conn() as conn:
            rows = conn.execute(
                """
                SELECT c.title_slug, c.step, c.stability, c.due,
                       p.title, p.topic, p.difficulty as prob_difficulty
                FROM cards c
                JOIN problems p ON c.title_slug = p.title_slug
                WHERE c.user_id = ? AND c.due <= ?
                ORDER BY c.due ASC
                """,
                (user_id, to_iso(now)),
            ).fetchall()
        typer.echo(f"Due now: {len(rows)}")
        if rows:
            typer.echo("Next up:")
            typer.echo(f"{'Title':<30} {'Topic':<15} {'Diff':<6} {'Step':<4} {'Stability':<9} {'Due':<19}")
            typer.echo("-" * 85)
            for r in rows[:limit]:
                due_dt = from_iso(r["due"])
                due_str = due_dt.strftime("%Y-%m-%d %H:%M") if due_dt else "N/A"
                stability = f"{float(r['stability'] or 0):.1f}"
                typer.echo(f"{r['title'][:28]:<30} {r['topic'][:14]:<15} {r['prob_difficulty']:<6} {r['step'] or 0:<4} {stability:<9} {due_str:<19}")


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
    store = SqliteStore()
    store.ensure_profile(user_id)
    store.ensure_initial_cards(user_id)
    now = _now_utc()

    if card_slug:
        # Get specific card by title_slug
        with store._conn() as conn:
            r = conn.execute(
                "SELECT card_id FROM cards WHERE user_id = ? AND title_slug = ?",
                (user_id, card_slug),
            ).fetchone()
        if not r:
            typer.echo(f"Card '{card_slug}' not found or not yours.")
            raise typer.Exit(1)
        card = store.get_card_by_id(user_id, r["card_id"])
        assert card is not None  # We just checked the card exists
    else:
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
