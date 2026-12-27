from dataclasses import dataclass
from typing import Optional


@dataclass
class Review:
    media_id: int
    user_id: int
    rating: int
    comment: str
    id: Optional[int] = None
    created_at: Optional[str] = None
    username: Optional[str] = None  # populated by joined queries for display
