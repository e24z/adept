import sqlite3
import json
from pathlib import Path
from collections import OrderedDict

script_dir = Path(__file__).resolve().parent
repo_root = script_dir.parents[1]
db_file = repo_root / "data" / "adept.db"
json_file = repo_root / "data" / "topics.json"

if not json_file.exists():
    raise FileNotFoundError(f"JSON file not found: {json_file}")

with open(json_file, "r") as file:
    data = json.load(file)

topics = [(topic, idx + 1) for idx, topic in enumerate(data["topics"].keys())]

print(topics)

with sqlite3.connect(str(db_file)) as conn:
    cursor = conn.cursor()
    cursor.executemany(
        "INSERT OR IGNORE INTO topics (topic, unlock_order) VALUES (?, ?)",
        topics,
    )
    cursor.execute("SELECT * FROM topics")
    print(f"Inserted {cursor.rowcount} rows.")
