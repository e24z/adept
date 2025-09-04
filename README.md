# Adept

Adept is a spaced-repetition tool for coding interview prep with **topic-gated progression**.  
It uses the [FSRS algorithm](https://github.com/open-spaced-repetition/fsrs) to schedule problem reviews and unlocks new topics only when you've mastered the fundamentals.

## How it works

1. **Start with fundamentals** – Begin with Array Fundamentals (the only unlocked topic).
2. **Master to progress** – FSRS tracks your performance; new topics unlock when you demonstrate mastery.
3. **Solve & rate** – Open problems on LeetCode, solve them, and rate your recall/difficulty.
4. **Intelligent progression** – Topics unlock in logical order (Arrays → Hash Tables → Two Pointers → etc.).

## Key Features

### 🚀 **Topic-Gated Progression**

-   **10 carefully sequenced topics** that build on each other
-   **Mastery-based unlocking** - no rushing ahead without solid foundations
-   **FSRS-powered scheduling** - problems resurface when your memory needs refreshing

### 🧠 **Memory-Aware Learning**

-   **Spaced repetition** using the scientifically-backed FSRS algorithm
-   **Difficulty tracking** - harder problems appear more frequently until mastered
-   **Decay modeling** - your mastery naturally decreases over time without practice

### 💻 **Streamlined Workflow**

-   **CLI-first** - no context switching from your terminal
-   **Direct LeetCode links** - opens problems in your browser automatically
-   **Lightweight** - local database, works offline

## Why Adept?

**Static checklists fail** because they treat learning as binary (done/not done) and ignore the psychology of skill acquisition.

**Adept recognizes that:**

-   **Fundamentals matter** - you can't succeed at advanced topics without solid basics
-   **Memory fades** - without review, even "solved" problems become foreign again
-   **Progression should be earned** - unlocking new topics only when you're truly ready

This creates a **sustainable learning loop** instead of the typical problem-grinding burnout.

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
