#!/usr/bin/env python3
"""
Quickstart macro system using existing topic data to create logical groupings.
This gets you to Phase 1 testing quickly while you perfect the NeetCode scraping.
"""

import sqlite3
from pathlib import Path

script_dir = Path(__file__).resolve().parent
repo_root = script_dir.parents[2]
db_file = repo_root / "data" / "adept.db"


def create_macro_tables():
    """Create the macro system tables"""
    conn = sqlite3.connect(db_file)

    with conn:
        cur = conn.cursor()

        # Create macros table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS macros (
                macro_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                slug TEXT UNIQUE NOT NULL,
                order_index INTEGER NOT NULL,
                description TEXT
            )
        """)

        # Create problem_macros junction table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS problem_macros (
                title_slug TEXT NOT NULL,
                macro_id INTEGER NOT NULL,
                order_within_macro INTEGER,
                PRIMARY KEY (title_slug, macro_id),
                FOREIGN KEY (title_slug) REFERENCES problems (title_slug) ON DELETE CASCADE,
                FOREIGN KEY (macro_id) REFERENCES macros (macro_id) ON DELETE CASCADE
            )
        """)

        # Create user_macro_progress table for tracking unlocks
        cur.execute("""
            CREATE TABLE IF NOT EXISTS user_macro_progress (
                user_id TEXT NOT NULL,
                macro_id INTEGER NOT NULL,
                is_unlocked INTEGER NOT NULL DEFAULT 0,
                unlocked_at TEXT,
                PRIMARY KEY (user_id, macro_id),
                FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE,
                FOREIGN KEY (macro_id) REFERENCES macros (macro_id) ON DELETE CASCADE
            )
        """)

        print("Created macro system tables")


def insert_quickstart_macros():
    """Insert logical macro groupings based on existing topic analysis"""

    # Define macros with logical progression
    macros = [
        {
            "order_index": 1,
            "name": "Array Fundamentals",
            "slug": "array-fundamentals",
            "description": "Basic array operations and iteration patterns",
        },
        {
            "order_index": 2,
            "name": "Hash Tables & Sets",
            "slug": "hash-tables-sets",
            "description": "Using hash maps for lookups and frequency counting",
        },
        {
            "order_index": 3,
            "name": "Two Pointers",
            "slug": "two-pointers",
            "description": "Efficient array traversal with multiple pointers",
        },
        {
            "order_index": 4,
            "name": "Stacks & Queues",
            "slug": "stacks-queues",
            "description": "LIFO and FIFO data structures for processing",
        },
        {
            "order_index": 5,
            "name": "Linked Lists",
            "slug": "linked-lists",
            "description": "Pointer manipulation and list operations",
        },
        {
            "order_index": 6,
            "name": "Binary Search",
            "slug": "binary-search",
            "description": "Efficient searching in sorted data",
        },
        {
            "order_index": 7,
            "name": "Tree Fundamentals",
            "slug": "tree-fundamentals",
            "description": "Basic tree traversal and properties",
        },
        {
            "order_index": 8,
            "name": "Graph Traversals",
            "slug": "graph-traversals",
            "description": "BFS, DFS, and connected components",
        },
        {
            "order_index": 9,
            "name": "Dynamic Programming Basics",
            "slug": "dp-basics",
            "description": "Memoization and optimal substructure",
        },
        {
            "order_index": 10,
            "name": "Advanced Techniques",
            "slug": "advanced-techniques",
            "description": "Complex algorithms and optimization",
        },
    ]

    conn = sqlite3.connect(db_file)

    with conn:
        cur = conn.cursor()

        for macro in macros:
            cur.execute(
                """
                INSERT OR REPLACE INTO macros (order_index, name, slug, description)
                VALUES (?, ?, ?, ?)
            """,
                (
                    macro["order_index"],
                    macro["name"],
                    macro["slug"],
                    macro["description"],
                ),
            )

        print(f"Inserted {len(macros)} macros")


def assign_problems_to_macros():
    """Assign problems to macros based on their primary topics"""

    # Mapping from topic patterns to macro_id
    topic_to_macro = {
        # Macro 1: Array Fundamentals
        1: [
            "two-sum",
            "contains-duplicate",
            "valid-anagram",
            "group-anagrams",
            "top-k-frequent-elements",
            "product-of-array-except-self",
            "valid-sudoku",
            "encode-and-decode-strings",
            "longest-consecutive-sequence",
        ],
        # Macro 2: Hash Tables & Sets (problems that primarily use hash tables)
        2: [
            "valid-anagram",
            "group-anagrams",
            "top-k-frequent-elements",
            "encode-and-decode-strings",
            "longest-consecutive-sequence",
        ],
        # Macro 3: Two Pointers
        3: [
            "valid-palindrome",
            "two-sum-ii-input-array-is-sorted",
            "3sum",
            "container-with-most-water",
            "trapping-rain-water",
        ],
        # Macro 4: Stacks & Queues
        4: [
            "valid-parentheses",
            "min-stack",
            "evaluate-reverse-polish-notation",
            "generate-parentheses",
            "daily-temperatures",
            "car-fleet",
            "largest-rectangle-in-histogram",
        ],
        # Macro 5: Linked Lists
        5: [
            "reverse-linked-list",
            "merge-two-sorted-lists",
            "reorder-list",
            "remove-nth-node-from-end-of-list",
            "copy-list-with-random-pointer",
            "add-two-numbers",
            "linked-list-cycle",
            "find-the-duplicate-number",
            "lru-cache",
            "merge-k-sorted-lists",
            "reverse-nodes-in-k-group",
        ],
        # Macro 6: Binary Search
        6: [
            "binary-search",
            "search-a-2d-matrix",
            "koko-eating-bananas",
            "find-minimum-in-rotated-sorted-array",
            "search-in-rotated-sorted-array",
            "time-based-key-value-store",
            "median-of-two-sorted-arrays",
        ],
        # Macro 7: Tree Fundamentals
        7: [
            "invert-binary-tree",
            "maximum-depth-of-binary-tree",
            "diameter-of-binary-tree",
            "balanced-binary-tree",
            "same-tree",
            "subtree-of-another-tree",
            "lowest-common-ancestor-of-a-binary-search-tree",
            "binary-tree-level-order-traversal",
            "binary-tree-right-side-view",
            "count-good-nodes-in-binary-tree",
            "validate-binary-search-tree",
            "kth-smallest-element-in-a-bst",
            "construct-binary-tree-from-preorder-and-inorder-traversal",
        ],
        # Macro 8: Graph Traversals
        8: [
            "number-of-islands",
            "clone-graph",
            "max-area-of-island",
            "pacific-atlantic-water-flow",
            "surrounded-regions",
            "rotting-oranges",
            "walls-and-gates",
            "course-schedule",
            "course-schedule-ii",
            "number-of-connected-components-in-an-undirected-graph",
            "graph-valid-tree",
            "word-ladder",
        ],
        # Macro 9: Dynamic Programming Basics
        9: [
            "climbing-stairs",
            "min-cost-climbing-stairs",
            "house-robber",
            "house-robber-ii",
            "longest-palindromic-substring",
            "palindromic-substrings",
            "decode-ways",
            "coin-change",
            "maximum-product-subarray",
            "word-break",
            "longest-increasing-subsequence",
            "partition-equal-subset-sum",
        ],
        # Macro 10: Advanced Techniques (remaining hard problems)
        10: [
            "alien-dictionary",
            "binary-tree-maximum-path-sum",
            "serialize-and-deserialize-binary-tree",
            "word-search-ii",
            "design-add-and-search-words-data-structure",
            "implement-trie-prefix-tree",
        ],
    }

    conn = sqlite3.connect(db_file)

    with conn:
        cur = conn.cursor()

        # Clear existing assignments
        cur.execute("DELETE FROM problem_macros")

        total_assigned = 0
        for macro_id, problem_slugs in topic_to_macro.items():
            for order, problem_slug in enumerate(problem_slugs, 1):
                # Check if problem exists
                cur.execute(
                    "SELECT title_slug FROM problems WHERE title_slug = ?",
                    (problem_slug,),
                )
                if cur.fetchone():
                    cur.execute(
                        """
                        INSERT OR REPLACE INTO problem_macros (title_slug, macro_id, order_within_macro)
                        VALUES (?, ?, ?)
                    """,
                        (problem_slug, macro_id, order),
                    )
                    total_assigned += 1
                else:
                    print(f"Warning: Problem '{problem_slug}' not found in database")

        print(f"Assigned {total_assigned} problems to macros")


def assign_remaining_problems():
    """Assign any unassigned problems to appropriate macros based on topics"""

    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row

    with conn:
        cur = conn.cursor()

        # Find problems not yet assigned to any macro
        cur.execute("""
            SELECT p.title_slug, p.title, p.difficulty,
                   GROUP_CONCAT(t.topic, ', ') as topics
            FROM problems p
            LEFT JOIN problem_topics pt ON p.title_slug = pt.title_slug  
            LEFT JOIN topics t ON pt.topic_slug = t.topic_slug
            LEFT JOIN problem_macros pm ON p.title_slug = pm.title_slug
            WHERE pm.title_slug IS NULL
            GROUP BY p.title_slug
            ORDER BY p.difficulty, p.title
        """)

        unassigned = cur.fetchall()

        print(f"\nFound {len(unassigned)} unassigned problems:")

        # Simple heuristic assignment based on topics
        assignments = []
        for problem in unassigned:
            topics = problem["topics"] or ""
            macro_id = None

            # Simple topic-based assignment logic
            if any(word in topics.lower() for word in ["array", "sorting"]):
                macro_id = 1  # Array Fundamentals
            elif any(word in topics.lower() for word in ["hash", "counting"]):
                macro_id = 2  # Hash Tables
            elif "two pointers" in topics.lower():
                macro_id = 3  # Two Pointers
            elif any(word in topics.lower() for word in ["stack", "queue"]):
                macro_id = 4  # Stacks & Queues
            elif "linked list" in topics.lower():
                macro_id = 5  # Linked Lists
            elif "binary search" in topics.lower():
                macro_id = 6  # Binary Search
            elif any(word in topics.lower() for word in ["tree", "binary tree"]):
                macro_id = 7  # Trees
            elif any(word in topics.lower() for word in ["graph", "bfs", "dfs"]):
                macro_id = 8  # Graphs
            elif "dynamic programming" in topics.lower():
                macro_id = 9  # DP
            else:
                macro_id = 10  # Advanced

            assignments.append((problem["title_slug"], macro_id))
            print(f"  {problem['title']} -> Macro {macro_id} (topics: {topics})")

        # Insert assignments
        for title_slug, macro_id in assignments:
            # Get next order for this macro
            cur.execute(
                """
                SELECT COALESCE(MAX(order_within_macro), 0) + 1 
                FROM problem_macros 
                WHERE macro_id = ?
            """,
                (macro_id,),
            )
            next_order = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO problem_macros (title_slug, macro_id, order_within_macro)
                VALUES (?, ?, ?)
            """,
                (title_slug, macro_id, next_order),
            )

        print(f"\nAssigned {len(assignments)} remaining problems")


def unlock_first_macro_for_users():
    """Unlock the first macro for all existing users"""

    conn = sqlite3.connect(db_file)

    with conn:
        cur = conn.cursor()

        # Get all users
        cur.execute("SELECT user_id FROM users")
        users = cur.fetchall()

        if users:
            # Unlock first macro for all users
            for (user_id,) in users:
                cur.execute(
                    """
                    INSERT OR REPLACE INTO user_macro_progress (user_id, macro_id, is_unlocked, unlocked_at)
                    VALUES (?, 1, 1, datetime('now'))
                """,
                    (user_id,),
                )

            print(f"Unlocked first macro for {len(users)} users")
        else:
            print(
                "No users found - they'll get first macro unlocked when they're created"
            )


def show_macro_summary():
    """Show a summary of the created macro system"""

    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row

    with conn:
        cur = conn.cursor()

        cur.execute("""
            SELECT m.macro_id, m.name, m.description, COUNT(pm.title_slug) as problem_count
            FROM macros m
            LEFT JOIN problem_macros pm ON m.macro_id = pm.macro_id
            GROUP BY m.macro_id
            ORDER BY m.order_index
        """)

        macros = cur.fetchall()

        print("\n" + "=" * 60)
        print("QUICKSTART MACRO SYSTEM SUMMARY")
        print("=" * 60)

        for macro in macros:
            print(
                f"\n{macro['macro_id']}. {macro['name']} ({macro['problem_count']} problems)"
            )
            print(f"   {macro['description']}")

        print(
            f"\nTotal: {sum(m['problem_count'] for m in macros)} problems across {len(macros)} macros"
        )
        print("\nNext steps:")
        print("1. Test the unlock logic")
        print("2. Create CLI commands for viewing due problems by macro")
        print("3. Get feedback from friends!")
        print("4. Refine with NeetCode data later")


if __name__ == "__main__":
    print("Creating quickstart macro system...")

    create_macro_tables()
    insert_quickstart_macros()
    assign_problems_to_macros()
    assign_remaining_problems()
    unlock_first_macro_for_users()
    show_macro_summary()

    print("\n✅ Quickstart macro system ready for testing!")
