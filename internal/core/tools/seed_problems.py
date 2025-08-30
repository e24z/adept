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

problems = data["data"]["favoriteQuestionList"]["questions"]
print(problems)
