import sqlite3
import json
from pathlib import Path

# list out paths
# read in json to a dictionary
# trim down to appropriate fields
# populate with sqlite

script_dir = Path(__file__).resolve().parent
repo_root = script_dir.parents[1]  # go up 4 levels

db_file = repo_root / "data" / "adept.db"
problem_file = repo_root / "data" / "problems.json"
topic_file = repo_root / "data" / "topics.json"

if not problem_file.exists():
    raise FileNotFoundError(f"JSON file not found: {problem_file}")
elif not topic_file.exists():
    raise FileNotFoundError(f"JSON file not found: {topic_file}")

with open(problem_file, "r") as file:
    problem_data = json.load(file)

with open(topic_file, "r") as file:
    topic_data = json.load(file)

questions = problem_data["data"]["favoriteQuestionList"]["questions"]
topics = topic_data["topics"]

# Create a lookup dict: problem title -> topic name
title_to_topic = {}
for topic_name, problem_titles in topics.items():
    for problem_title in problem_titles:
        # Normalize titles for lookup (lowercase, remove spaces, hyphens, parentheses)
        normalized_title = (
            problem_title.lower()
            .replace(" ", "")
            .replace("-", "")
            .replace("(", "")
            .replace(")", "")
        )
        title_to_topic[normalized_title] = topic_name

problems = []
for q in questions:
    title_slug = q["titleSlug"]
    title = q["title"]

    # Normalize the title for lookup
    normalized_title = (
        title.lower()
        .replace(" ", "")
        .replace("-", "")
        .replace("(", "")
        .replace(")", "")
    )

    # Look up the topic for this problem title
    topic = title_to_topic.get(normalized_title)
    if not topic:
        print(f"Warning: No topic found for '{title}'")
        continue

    frontend_id = q["questionFrontendId"]
    difficulty = q["difficulty"]
    is_paid_only = 1 if q["paidOnly"] else 0
    problems.append((title_slug, topic, title, frontend_id, difficulty, is_paid_only))

with sqlite3.connect(str(db_file)) as conn:
    cursor = conn.cursor()
    cursor.executemany(
        "INSERT OR IGNORE INTO problems (title_slug, topic, title, frontend_id, difficulty, is_paid_only) VALUES (?, ?, ?, ?, ?, ?)",
        problems,
    )
    print(f"Inserted {cursor.rowcount} rows.")
