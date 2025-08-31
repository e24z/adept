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

problem_topic_pairs = []
for q in questions:
    title_slug = q["titleSlug"]
    for tag in q["topicTags"]:
        topic_slug = tag["slug"]
        # Create one pair for each problem-topic relationship
        problem_topic_pairs.append((title_slug, topic_slug))

with sqlite3.connect(str(db_file)) as conn:
    cursor = conn.cursor()
    cursor.executemany(
        "INSERT OR IGNORE INTO problem_topics (title_slug, topic_slug) VALUES (?, ?)",
        problem_topic_pairs,
    )
    print(f"Inserted {cursor.rowcount} rows.")
