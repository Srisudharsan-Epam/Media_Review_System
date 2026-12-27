from typing import List

from app.database.connection import session_scope


class FavoriteRepository:
    def add(self, user_id: int, media_id: int) -> bool:
        """Returns True if a new favorite row was created, False if it
        already existed (idempotent favoriting)."""
        with session_scope() as conn:
            existing = conn.execute(
                "SELECT 1 FROM favorites WHERE user_id = ? AND media_id = ?",
                (user_id, media_id),
            ).fetchone()
            if existing:
                return False
            conn.execute(
                "INSERT INTO favorites (user_id, media_id) VALUES (?, ?)",
                (user_id, media_id),
            )
            return True

    def get_user_ids_favoriting(self, media_id: int) -> List[int]:
        with session_scope() as conn:
            rows = conn.execute(
                "SELECT user_id FROM favorites WHERE media_id = ?", (media_id,)
            ).fetchall()
            return [row["user_id"] for row in rows]

    def get_media_ids_for_user(self, user_id: int) -> List[int]:
        with session_scope() as conn:
            rows = conn.execute(
                "SELECT media_id FROM favorites WHERE user_id = ?", (user_id,)
            ).fetchall()
            return [row["media_id"] for row in rows]
