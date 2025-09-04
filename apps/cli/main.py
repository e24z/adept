#!/usr/bin/env python3
"""
Adept CLI - Thin application layer that imports from private adept package
"""

import typer
import sqlite3
from pathlib import Path
from rich import print as rprint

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

def main():
    """Entry point for the CLI"""
    app()

if __name__ == "__main__":
    main()