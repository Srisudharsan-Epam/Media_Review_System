from dataclasses import dataclass
from typing import Optional


@dataclass
class User:
    username: str
    password_hash: str
    salt: str
    id: Optional[int] = None
    created_at: Optional[str] = None
