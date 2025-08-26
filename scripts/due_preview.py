import sqlite3

DB = "data/adept.db"
USER_ID = "local-dev"

def main():
    with sqlite3.connect(DB) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        
        cur.execute("""
            SELECT c.card_id, c.title_slug, p.title,
                   c.state, c.step, c.stability, c.difficulty_srs,
                   c.due, c.last_review, c.reps, c.lapses
            FROM cards c
            JOIN problems p USING(title_slug)
            WHERE c.user_id = ? AND c.due <= datetime('now')
            ORDER BY c.due
            LIMIT 1
        """, (USER_ID,))

        row = cur.fetchone()

        if not row:
            print('no cards due')
            return
        
        print('next due card:')

        for key in ["card_id","title_slug","title","state","step",
                    "stability","difficulty_srs","due","last_review",
                    "reps","lapses"]:
            print(f"{key}: {row[key]}")

if __name__ == "__main__":
    main()
