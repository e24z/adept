#!/usr/bin/env python3
"""
Adept CLI - Thin application layer that imports from private adept package
"""

import typer
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from rich import print as rprint

from adept import UserClient
from adept.sqlite_store import SqliteStore

app = typer.Typer(help="Adept - Spaced repetition for coding interview prep")


# Database path (relative to project root)
def get_db_path():
    # Find the project root (where pyproject.toml is)
    current = Path(__file__).resolve()
    while current.parent != current:
        if (current / "pyproject.toml").exists():
            return current / "data" / "adept.db"
        current = current.parent
    raise RuntimeError("Could not find project root")


@app.command()
def hello():
    """Test command to make sure CLI works"""
    rprint("🎉 [bold green]Adept CLI is working![/bold green]")


@app.command()
def status():
    """Show your current progress"""
    rprint("📊 [blue]Status command[/blue]")

    db_file = get_db_path()
    rprint(f"🔍 Database path: {db_file}")
    rprint(f"🔍 Database exists: {db_file.exists()}")

    conn = sqlite3.connect(db_file)
    with conn:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM macros")
        total_macros = cur.fetchone()[0]
        rprint(f"📊 [blue]Total macros: {total_macros}[/blue]")


@app.command()
def due():
    """Present due queue to user."""
    due_queue = UserClient.fetch_due_queue("github_1")

    # for problem in dq, pretty-print title and make a hyperlink.

    for problem in due_queue:
        rprint(
            f"[teal][link=https://leetcode.com/problems/{problem['title_slug']}]{problem['title']}[/link][/teal]"
        )


@app.command()
def review(user_id: str = "github_1"):
    store = SqliteStore()
    now = datetime.now(timezone.utc)
    due = list(store.get_due_cards(user_id, now, limit=1))
    if not due:
        typer.echo("No cards due.")
        raise typer.Exit()

    c = due[0]
    typer.echo(f"\n{c.title_slug}\n(grade 1..4)")
    grade = int(input("> ").strip())

    # placeholder schedule bump (swap with FSRS later)
    bump = {1: 1, 2: 3, 3: 7, 4: 21}.get(grade, 1)
    c.step = (c.step or 0) + 1
    c.stability = (c.stability or 0.0) + 0.1 * grade
    c.difficulty = max(0.0, (c.difficulty or 5.0) + (0.2 - 0.1 * grade))
    c.last_review = now
    c.due = now + timedelta(days=bump)

    store.record_review(user_id, c.card_id, grade, now)
    store.update_card_schedule(c)
    typer.echo("✅ Saved review.")


def main():
    """Entry point for the CLI"""
    app()


if __name__ == "__main__":
    main()
