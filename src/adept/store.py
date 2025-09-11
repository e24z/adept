# src/adept/store.py
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, Iterable, Optional


@dataclass
class Card:
    card_id: int
    user_id: str
    title_slug: str
    step: int
    stability: float
    difficulty: float
    due: datetime
    last_review: Optional[datetime] = None


class Store(Protocol):
    def get_due_cards(
        self, user_id: str, now: datetime, limit: int = 50
    ) -> Iterable[Card]: ...
    def record_review(
        self, user_id: str, card_id: int, grade: int, ts: datetime
    ) -> None: ...
    def update_card_schedule(self, card: Card) -> None: ...
