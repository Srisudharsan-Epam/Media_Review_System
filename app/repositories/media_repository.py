import json
from typing import List, Optional

from app.database.connection import session_scope
from app.factories.media_factory import MediaFactory
from app.models.media import Media

# Shared SELECT: joins reviews to compute a live average rating / count so
# every read path (list/search/top-rated) sees consistent numbers without
# duplicating the aggregation logic.
_SELECT_WITH_RATING = """
    SELECT m.*,
           ROUND(AVG(r.rating), 2) AS average_rating,
           COUNT(r.id) AS review_count
    FROM media m
    LEFT JOIN reviews r ON r.media_id = m.id
"""


class MediaRepository:
    def get_all(self) -> List[Media]:
        with session_scope() as conn:
            rows = conn.execute(
                _SELECT_WITH_RATING + " GROUP BY m.id ORDER BY m.id"
            ).fetchall()
            return [MediaFactory.from_row(row) for row in rows]

    def get_by_id(self, media_id: int) -> Optional[Media]:
        with session_scope() as conn:
            row = conn.execute(
                _SELECT_WITH_RATING + " WHERE m.id = ? GROUP BY m.id", (media_id,)
            ).fetchone()
            return MediaFactory.from_row(row) if row else None

    def search_by_title(self, title_query: str) -> List[Media]:
        with session_scope() as conn:
            rows = conn.execute(
                _SELECT_WITH_RATING + " WHERE m.title LIKE ? GROUP BY m.id ORDER BY m.title",
                (f"%{title_query}%",),
            ).fetchall()
            return [MediaFactory.from_row(row) for row in rows]

    def get_top_rated(self, limit: int = 10) -> List[Media]:
        with session_scope() as conn:
            rows = conn.execute(
                _SELECT_WITH_RATING
                + " GROUP BY m.id HAVING COUNT(r.id) > 0"
                  " ORDER BY average_rating DESC, review_count DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [MediaFactory.from_row(row) for row in rows]

    def get_by_genres(self, genres: List[str], exclude_ids: List[int], limit: int) -> List[Media]:
        if not genres:
            return []
        with session_scope() as conn:
            placeholders = ",".join("?" for _ in genres)
            exclude_clause = ""
            params = list(genres)
            if exclude_ids:
                exclude_placeholders = ",".join("?" for _ in exclude_ids)
                exclude_clause = f" AND m.id NOT IN ({exclude_placeholders})"
                params += list(exclude_ids)
            params.append(limit)
            rows = conn.execute(
                _SELECT_WITH_RATING
                + f" WHERE m.genre IN ({placeholders}){exclude_clause}"
                  " GROUP BY m.id ORDER BY average_rating DESC LIMIT ?",
                params,
            ).fetchall()
            return [MediaFactory.from_row(row) for row in rows]

    def create(self, media: Media) -> Media:
        with session_scope() as conn:
            cursor = conn.execute(
                "INSERT INTO media (media_type, title, genre, release_year, details) "
                "VALUES (?, ?, ?, ?, ?)",
                (media.media_type, media.title, media.genre, media.release_year, media.details_json()),
            )
            media.id = cursor.lastrowid
            return media

    def exists(self, media_id: int) -> bool:
        with session_scope() as conn:
            row = conn.execute("SELECT 1 FROM media WHERE id = ?", (media_id,)).fetchone()
            return row is not None
