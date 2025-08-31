import sqlite3
import json
from pathlib import Path

script_dir = Path(__file__).resolve().parent
repo_root = script_dir.parents[2]
db_file = repo_root / "data" / "adept.db"
json_file = repo_root / "data" / "problems.json"

if not json_file.exists():
    raise FileNotFoundError(f"JSON file not found: {json_file}")

with open(json_file, "r") as file:
    data = json.load(file)

questions = data["data"]["favoriteQuestionList"]["questions"]

topics = {}
for q in questions:
    # loop over topic tags key for all questions
    # add slug as key with value of name
    for tag in q["topicTags"]:
        topics[tag["slug"]] = tag["name"]

topic_data = [(slug, name) for slug, name in topics.items()]

with sqlite3.connect(str(db_file)) as conn:
    cursor = conn.cursor()
    cursor.executemany(
        "INSERT OR IGNORE INTO topics (topic_slug, topic) VALUES (?, ?)",
        topic_data,
    )
    print(f"Inserted {cursor.rowcount} rows.")
