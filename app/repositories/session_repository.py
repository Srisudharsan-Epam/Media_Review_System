from datetime import datetime, timedelta, timezone
from typing import Optional

from app.database.connection import session_scope
import config


class SessionRepository:
    def create(self, token: str, user_id: int) -> str:
        expires_at = (datetime.now(timezone.utc) + timedelta(hours=config.SESSION_TTL_HOURS)).isoformat()
        with session_scope() as conn:
            conn.execute(
                "INSERT INTO sessions (token, user_id, expires_at) VALUES (?, ?, ?)",
                (token, user_id, expires_at),
            )
        return expires_at

    def get_valid_user_id(self, token: str) -> Optional[int]:
        with session_scope() as conn:
            row = conn.execute(
                "SELECT user_id, expires_at FROM sessions WHERE token = ?", (token,)
            ).fetchone()
            if not row:
                return None
            expires_at = datetime.fromisoformat(row["expires_at"])
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at < datetime.now(timezone.utc):
                return None
            return row["user_id"]

    def delete(self, token: str) -> None:
        with session_scope() as conn:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
