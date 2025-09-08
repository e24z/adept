#!/usr/bin/env python3
"""
Migration: Add stability_after and difficulty_after columns to reviews table

This migration adds columns to track the card's stability and difficulty
values after each review, enabling analytics on learning progress.
"""

import sqlite3
from pathlib import Path


def get_db_path():
    """Get path to the database"""
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parents[1]  # Go up 2 levels: tools -> internal -> repo_root
    return repo_root / "data" / "adept.db"


def migrate():
    """Add stability_after and difficulty_after columns to reviews table"""
    db_path = get_db_path()

    if not db_path.exists():
        print(f"❌ Database not found at {db_path}")
        return False

    print(f"🔧 Migrating database at {db_path}")

    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()

        # Check if columns already exist
        cursor.execute("PRAGMA table_info(reviews)")
        columns = [row[1] for row in cursor.fetchall()]

        if "stability_after" in columns and "difficulty_after" in columns:
            print("✅ Migration already applied - columns exist")
            return True

        try:
            # Add the new columns
            if "stability_after" not in columns:
                cursor.execute("ALTER TABLE reviews ADD COLUMN stability_after REAL")
                print("✅ Added stability_after column")

            if "difficulty_after" not in columns:
                cursor.execute("ALTER TABLE reviews ADD COLUMN difficulty_after REAL")
                print("✅ Added difficulty_after column")

            # Note: We're not backfilling existing reviews since we don't have
            # the post-review stability/difficulty values. Future reviews will
            # populate these columns.

            conn.commit()
            print("✅ Migration completed successfully")
            return True

        except sqlite3.Error as e:
            print(f"❌ Migration failed: {e}")
            return False


def verify_migration():
    """Verify the migration was applied correctly"""
    db_path = get_db_path()

    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(reviews)")
        columns = {row[1]: row[2] for row in cursor.fetchall()}

        required_columns = {"stability_after": "REAL", "difficulty_after": "REAL"}

        for col_name, col_type in required_columns.items():
            if col_name not in columns:
                print(f"❌ Column {col_name} missing")
                return False
            if columns[col_name] != col_type:
                print(
                    f"❌ Column {col_name} has wrong type: {columns[col_name]} (expected {col_type})"
                )
                return False

        print("✅ Migration verification passed")
        return True


if __name__ == "__main__":
    print("🚀 Starting migration: Add review metrics columns")

    if migrate():
        if verify_migration():
            print("🎉 Migration completed and verified!")
        else:
            print("⚠️  Migration completed but verification failed")
    else:
        print("💥 Migration failed")
