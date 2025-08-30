import sqlite3
from pathlib import Path

def create_db(schema_path, db_path):
    """Create SQLite DB from schema file."""
    with sqlite3.connect(db_path) as conn:

        with open(schema_path, 'r') as f:
            schema = f.read()
        conn.executescript(schema)
        print(f"Database created at {db_path}.")
        
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        print("Tables in the database:")
        for table in tables:
            print(f"  - {table[0]}")

if __name__ == "__main__":

    repo_root = Path(__file__).parent.parent.parent.parent
    schema_file = repo_root / "internal" / "sql" / "schema.sql"
    db_file = repo_root / "data" / "adept.db"
    
    create_db(schema_file, db_file)