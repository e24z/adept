import sqlite3
import json
from pathlib import Path

# list out paths
# read in json to a dictionary
# trim down to appropriate fields
# populate with sqlite

script_dir = Path(__file__).resolve().parent
repo_root = script_dir.parents[2]  # go up 4 levels
db_file = repo_root / "data" / "adept.db"
json_file = repo_root / "data" / "problems.json"

if not json_file.exists():
    raise FileNotFoundError(f"JSON file not found: {json_file}")

with open(json_file, "r") as file:
    data = json.load(file)

questions = data["data"]["favoriteQuestionList"]["questions"]

problems = []
for q in questions:
    title_slug = q["titleSlug"]
    title = q["title"]
    frontend_id = q["questionFrontendId"]
    difficulty = q["difficulty"]
    is_paid_only = 1 if q["paidOnly"] else 0
    problems.append((title_slug, title, frontend_id, difficulty, is_paid_only))

with sqlite3.connect(str(db_file)) as conn:
    cursor = conn.cursor()
    cursor.executemany(
        "INSERT OR IGNORE INTO problems (title_slug, title, frontend_id, difficulty, is_paid_only) VALUES (?, ?, ?, ?, ?)",
        problems,
    )
    print(f"Inserted {cursor.rowcount} rows.")
