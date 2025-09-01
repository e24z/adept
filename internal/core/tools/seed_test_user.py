import sqlite3
from pathlib import Path

script_dir = Path(__file__).resolve().parent
repo_root = script_dir.parents[2]
db_file = repo_root / "data" / "adept.db"

conn = sqlite3.connect(db_file)

with conn:
    conn.execute(
        """
    INSERT OR IGNORE INTO users (user_id, github_login) 
    VALUES ('test-user', 'testuser');
    """
    )
