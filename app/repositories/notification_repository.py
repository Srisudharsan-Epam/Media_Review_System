from typing import List, Optional

from app.database.connection import session_scope


class NotificationRepository:
    def create(self, user_id: int, media_id: int, review_id: Optional[int], message: str) -> int:
        with session_scope() as conn:
            cursor = conn.execute(
                "INSERT INTO notifications (user_id, media_id, review_id, message) "
                "VALUES (?, ?, ?, ?)",
                (user_id, media_id, review_id, message),
            )
            return cursor.lastrowid

    def get_for_media(self, media_id: int, user_id: Optional[int] = None) -> List[dict]:
        query = "SELECT * FROM notifications WHERE media_id = ?"
        params = [media_id]
        if user_id is not None:
            query += " AND user_id = ?"
            params.append(user_id)
        query += " ORDER BY created_at DESC"
        with session_scope() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(row) for row in rows]

    def count_unread_for_user(self, user_id: int) -> int:
        with session_scope() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS c FROM notifications WHERE user_id = ? AND is_read = 0",
                (user_id,),
            ).fetchone()
            return row["c"]

    def mark_read(self, notification_ids: List[int]) -> None:
        if not notification_ids:
            return
        placeholders = ",".join("?" for _ in notification_ids)
        with session_scope() as conn:
            conn.execute(
                f"UPDATE notifications SET is_read = 1 WHERE id IN ({placeholders})",
                notification_ids,
            )
