#!/usr/bin/env python3
"""
Adept CLI - Start simple and build up
"""

import typer
from rich import print as rprint

app = typer.Typer(help="Adept - Spaced repetition for coding interview prep")


@app.command()
def hello():
    """Test command to make sure CLI works"""
    rprint("🎉 [bold green]Adept CLI is working![/bold green]")


@app.command()
def status():
    """Show your current progress"""
    rprint("📊 [blue]Status command - coming soon![/blue]")


if __name__ == "__main__":
    app()
