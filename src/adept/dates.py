# src/adept/dates.py
from datetime import datetime, timezone


def to_iso(dt: datetime) -> str:
    """
    Store as ISO8601 with offset, seconds precision.
    Example: '2025-09-11T18:45:00+00:00'
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def from_iso(s: str) -> datetime:
    """
    Accepts '...+00:00', '...Z', with or without fractional seconds / 'T' vs space.
    Always returns timezone-aware UTC.
    """
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)  # robust to 'T' or space, fractions, offsets
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
