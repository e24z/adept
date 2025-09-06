# Adept

Adept is a spaced-repetition tool for coding interview prep with **topic-gated progression**.  
It uses the [FSRS algorithm](https://github.com/open-spaced-repetition/fsrs) to schedule problem reviews and unlocks new topics only when you've mastered the fundamentals.

## Why Adept?

Existing checklists like NeetCode show binary progress (done / not done).  
Adept adds a memory-aware learning loop so your mastery decays realistically and resurfaces problems at the right time.

**Adept recognizes that:**

-   **Fundamentals matter** - you can't succeed at advanced topics without solid basics
-   **Memory fades** - without review, even "solved" problems become foreign again
-   **Progression should be earned** - unlocking new topics only when you're truly ready

This creates a **sustainable learning loop** instead of the typical problem-grinding burnout.

## Features

-   Links directly to LeetCode problem statements (no redistribution of content).
-   Tracks problem metadata (slug, difficulty, free/paid).
-   Stores user progress with FSRS parameters (stability, difficulty, due date, reps, lapses).
-   Lightweight CLI workflow.
-   Designed for extensibility.

## Status

-   Current focus: local CLI prototype.
-   Future plans: web app, sync, analytics, team support.

## Disclaimer

Adept does not host or redistribute problem statements.  
It links to problems hosted on LeetCode — please respect LeetCode’s Terms of Service.
