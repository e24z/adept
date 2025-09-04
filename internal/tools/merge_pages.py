#!/usr/bin/env python3
"""
Merge data/page0.json and data/page1.json into data/merged.json.
Keeps the outer shape and concatenates questions, de-duplicating by `id`.
Sets `hasMore` to False if we've gathered at least `totalLength` questions.

Usage:
    python merge_pages.py [input0] [input1] [output]
    python merge_pages.py --dry-run            # show a detailed report, don't write
    python merge_pages.py --strict             # fail on malformed items

Defaults:
    input0 = data/page0.json
    input1 = data/page1.json
    output = data/merged.json
"""

from __future__ import annotations

import json
import argparse
import sys
from pathlib import Path


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def is_valid_question(q: dict) -> bool:
    """Minimal schema gate: require an integer `id` and a string `title`.
    Many other fields are passthrough.
    """
    try:
        return isinstance(q.get("id"), int) and isinstance(q.get("title"), str)
    except Exception:
        return False


def extract_nodes(j: dict):
    d = j.get("data", {})
    fql = d.get("favoriteQuestionList", {})
    questions = fql.get("questions", [])
    total_length = fql.get("totalLength")
    has_more = fql.get("hasMore")
    return questions, total_length, has_more


def build_merged(q0: list[dict], q1: list[dict], total0, total1):
    # Combine and de-duplicate by `id`, preserving first occurrence order
    combined: list[dict] = []
    seen_ids: set[int] = set()
    dup_count = 0
    for q in q0 + q1:
        qid = q.get("id")
        if not isinstance(qid, int):
            # Skip invalid ids here; outer caller may account for this
            continue
        if qid in seen_ids:
            dup_count += 1
            continue
        seen_ids.add(qid)
        combined.append(q)

    # Prefer an explicit totalLength if present (fall back across inputs)
    total_length = next((t for t in (total0, total1) if isinstance(t, int)), None)
    # Determine hasMore based on whether we met total_length if known; else default to True
    if isinstance(total_length, int):
        has_more = len(combined) < total_length
    else:
        has_more = True

    merged = {
        "data": {
            "favoriteQuestionList": {
                "questions": combined,
                "totalLength": total_length
                if total_length is not None
                else len(combined),
                "hasMore": has_more,
            }
        }
    }
    return merged, dup_count


def analyze(q0_all: list[dict], q1_all: list[dict]) -> dict:
    """Produce a deterministic, human-readable analysis to verify the merge."""

    def ids(lst):
        return [q.get("id") for q in lst if isinstance(q.get("id"), int)]

    q0_valid = [q for q in q0_all if is_valid_question(q)]
    q1_valid = [q for q in q1_all if is_valid_question(q)]
    q0_invalid = len(q0_all) - len(q0_valid)
    q1_invalid = len(q1_all) - len(q1_valid)

    set0 = set(ids(q0_valid))
    set1 = set(ids(q1_valid))
    overlap = set0 & set1

    return {
        "q0_total": len(q0_all),
        "q1_total": len(q1_all),
        "q0_valid": len(q0_valid),
        "q1_valid": len(q1_valid),
        "q0_invalid": q0_invalid,
        "q1_invalid": q1_invalid,
        "overlap_count": len(overlap),
        "overlap_sample": sorted(list(overlap))[:10],
    }


def format_report(stats: dict, merged: dict, dup_count: int) -> str:
    fql = merged["data"]["favoriteQuestionList"]
    lines = [
        "Merge Report:",
        f"  page0: total={stats['q0_total']} valid={stats['q0_valid']} invalid={stats['q0_invalid']}",
        f"  page1: total={stats['q1_total']} valid={stats['q1_valid']} invalid={stats['q1_invalid']}",
        f"  overlapping ids between pages: {stats['overlap_count']}"
        + (f" sample={stats['overlap_sample']}" if stats["overlap_count"] else ""),
        f"  combined unique questions: {len(fql['questions'])} (skipped duplicates during merge: {dup_count})",
        f"  totalLength: {fql['totalLength']}",
        f"  hasMore: {fql['hasMore']} (hasMore == len<totalLength: {len(fql['questions'])} < {fql['totalLength']} -> {len(fql['questions']) < fql['totalLength']})",
    ]
    # Quick invariant checks
    issues = []
    if not isinstance(fql.get("questions"), list):
        issues.append("questions is not a list")
    if (
        isinstance(fql.get("totalLength"), int)
        and len(fql["questions"]) > fql["totalLength"]
    ):
        issues.append("combined length exceeds totalLength")
    if issues:
        lines.append("  WARNINGS: " + "; ".join(issues))
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Merge two paginated LeetCode JSON files"
    )
    parser.add_argument("input0", nargs="?", help="Path to page0.json")
    parser.add_argument("input1", nargs="?", help="Path to page1.json")
    parser.add_argument("output", nargs="?", help="Path to output merged.json")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Analyze and print a report, do not write output",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail on malformed question items (missing id/title)",
    )
    args = parser.parse_args(argv[1:])

    root = Path(__file__).parent
    in0 = Path(args.input0) if args.input0 else root / "data/page0.json"
    in1 = Path(args.input1) if args.input1 else root / "data/page1.json"
    out = Path(args.output) if args.output else root / "data/merged.json"

    j0 = load_json(in0)
    j1 = load_json(in1)

    # Navigate to the questions list in both files
    q0_all, total0, _has_more0 = extract_nodes(j0)
    q1_all, total1, _has_more1 = extract_nodes(j1)

    # Optionally enforce strict schema
    if args.strict:
        bad0 = [q for q in q0_all if not is_valid_question(q)]
        bad1 = [q for q in q1_all if not is_valid_question(q)]
        if bad0 or bad1:
            print(
                f"Strict mode: found malformed items: page0={len(bad0)} page1={len(bad1)}",
                file=sys.stderr,
            )
            return 2

    merged, dup_count = build_merged(q0_all, q1_all, total0, total1)
    stats = analyze(q0_all, q1_all)
    report = format_report(stats, merged, dup_count)

    print(report)
    if args.dry_run:
        print("\nDry run: no file written.")
        return 0

    save_json(out, merged)
    print(f"\nWrote: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
