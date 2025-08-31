# Adept

Adept is a spaced-repetition tool for coding interview prep.  
It uses the [FSRS algorithm](https://github.com/open-spaced-repetition/fsrs) to schedule problem reviews and decay mastery over time.

## How it works

1. **Problem set** – Start with a curated list of problems (default: [NeetCode 150](https://neetcode.io/roadmap)).
2. **Review queue** – FSRS selects the next problem due for practice.
3. **Solve & rate** – Open the problem on LeetCode, solve it, and rate your recall/difficulty.
4. **Update progress** – Adept logs the review and updates scheduling data.

## Features

-   Links directly to LeetCode problem statements (no redistribution of content).
-   Tracks problem metadata (slug, difficulty, free/paid).
-   Stores user progress with FSRS parameters (stability, difficulty, due date, reps, lapses).
-   Lightweight CLI workflow.
-   Designed for extensibility.

## Why Adept?

Existing checklists like NeetCode show binary progress (done / not done).  
Adept adds a memory-aware learning loop so your mastery decays realistically and resurfaces problems at the right time.

## Status

-   Current focus: local CLI prototype + NC150 default set.
-   Future plans: web app, sync, analytics, team support.

## Disclaimer

Adept does not host or redistribute problem statements.  
It links to problems hosted on LeetCode — please respect LeetCode’s Terms of Service.
