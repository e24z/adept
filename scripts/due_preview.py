import sqlite3

DB = "data/adept.db"
USER_ID = "local-dev"

def main():
    with sqlite3.connect(DB) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
