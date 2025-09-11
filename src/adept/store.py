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
    def create_user(self, user_id: str, handle: Optional[str] = None) -> None: ...
    def get_due_cards(
        self, user_id: str, now: datetime, limit: int = 50
    ) -> Iterable[Card]: ...
    def update_card_schedule(self, card: Card) -> None: ...
    def get_card_by_id(self, user_id: str, card_id: int) -> Optional[Card]: ...
    def record_review(
        self,
        user_id: str,
        card_id: int,
        grade: int,
        ts: datetime,
        stability_after: Optional[float] = None,
        difficulty_after: Optional[float] = None,
    ) -> None: ...
    def ensure_profile(self, user_id: str, handle: Optional[str] = None) -> None: ...
    def ensure_initial_cards(self, user_id: str) -> None: ...
    def unlock_topic(self, user_id: str, topic_slug: str) -> None: ...
