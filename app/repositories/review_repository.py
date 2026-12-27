from typing import List, Optional

from app.database.connection import session_scope
from app.models.review import Review


class ReviewRepository:
    def add(self, review: Review) -> Review:
        with session_scope() as conn:
            cursor = conn.execute(
                "INSERT INTO reviews (media_id, user_id, rating, comment) VALUES (?, ?, ?, ?)",
                (review.media_id, review.user_id, review.rating, review.comment),
            )
            review.id = cursor.lastrowid
            return review

    def get_for_media(self, media_id: int) -> List[Review]:
        with session_scope() as conn:
            rows = conn.execute(
                """
                SELECT r.*, u.username FROM reviews r
                JOIN users u ON u.id = r.user_id
                WHERE r.media_id = ?
                ORDER BY r.created_at DESC
                """,
                (media_id,),
            ).fetchall()
            return [self._row_to_review(row) for row in rows]

    def get_for_user(self, user_id: int) -> List[Review]:
        with session_scope() as conn:
            rows = conn.execute(
                "SELECT * FROM reviews WHERE user_id = ? ORDER BY created_at DESC",
                (user_id,),
            ).fetchall()
            return [self._row_to_review(row) for row in rows]

    def average_rating_for_media(self, media_id: int) -> Optional[float]:
        with session_scope() as conn:
            row = conn.execute(
                "SELECT ROUND(AVG(rating), 2) AS avg_rating FROM reviews WHERE media_id = ?",
                (media_id,),
            ).fetchone()
            return row["avg_rating"]

    @staticmethod
    def _row_to_review(row) -> Review:
        return Review(
            id=row["id"],
            media_id=row["media_id"],
            user_id=row["user_id"],
            rating=row["rating"],
            comment=row["comment"],
            created_at=row["created_at"],
            username=row["username"] if "username" in row.keys() else None,
        )
