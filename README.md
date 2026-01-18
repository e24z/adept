# Adept

[![Python 3.13+](https://img.shields.io/badge/python-3.13+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Adept is a spaced-repetition CLI tool for coding interview prep with **topic-gated progression**.

It uses the [FSRS algorithm](https://github.com/open-spaced-repetition/py-fsrs) to schedule LeetCode problem reviews and unlocks new topics only when you've mastered the fundamentals.

## Why Adept?

Existing checklists like NeetCode show binary progress (done / not done). Adept adds a **memory-aware learning loop** so your mastery decays realistically and resurfaces problems at the right time.

- **Fundamentals matter** - you can't succeed at advanced topics without solid basics
- **Memory fades** - without review, even "solved" problems become foreign again
- **Progression should be earned** - new topics unlock only when you're truly ready

This creates a **sustainable learning loop** instead of the typical problem-grinding burnout.

## Installation

```bash
# Clone the repository
git clone https://github.com/e24z/adept.git
cd adept

# Install with pip (or uv)
pip install -e .
```

## Quick Start

```bash
# Set your user ID
adept config --default-user-id myname

# Check your status (creates cards on first run)
adept status

# Review a due card
adept review

# View recent reviews
adept log

# Check topic progress
adept progress
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `adept config --default-user-id <id>` | Set your default user ID |
| `adept status` | Show cards due now |
| `adept status --all` | Show all cards |
| `adept review` | Review the next due card |
| `adept review --card <slug>` | Review a specific card |
| `adept log` | Show recent review history |
| `adept progress` | Show topic unlock status |
| `adept clear` | Clear all your data |

## How It Works

1. **Topics unlock progressively** - Start with "Arrays & Hashing", unlock the next topic when you've mastered 80% of current cards (stability >= 21 days)
2. **FSRS scheduling** - Cards are scheduled based on your review performance using the Free Spaced Repetition Scheduler algorithm
3. **Grade your reviews** - After attempting a problem, grade yourself 1-4:
   - `1` = Again (forgot, need to relearn)
   - `2` = Hard (struggled but got it)
   - `3` = Good (normal recall)
   - `4` = Easy (instant recall)

## Data Storage

- Config: `~/.adept/config.json`
- Database: `~/.adept/adept.db`

The database is auto-created on first run with problem data from the included curriculum.

## Features

- Links directly to LeetCode problem statements (no redistribution of content)
- Tracks problem metadata (slug, difficulty, free/paid)
- Stores user progress with FSRS parameters (stability, difficulty, due date)
- Topic-gated progression based on mastery
- Lightweight CLI workflow

## Status

This is an early release (v0.1.0). Current focus is the local CLI prototype.

Future plans:
- Web app with sync
- Analytics dashboard
- More curriculum options

## Disclaimer

Adept does not host or redistribute problem statements. It links to problems hosted on LeetCode. Please respect LeetCode's Terms of Service.

## License

MIT License - see [LICENSE](LICENSE) for details.
