"""
Factory Pattern -- centralizes the construction (and validation) of the
three supported media categories so callers never `if media_type == ...`
scattered across the codebase. Adding a fourth media type later only
means adding a class + one registry entry here.
"""
from typing import Any, Dict, Optional, Type

from app.models.media import Media, Movie, Song, WebShow


class UnknownMediaTypeError(ValueError):
    pass


class MediaFactory:
    _registry: Dict[str, Type[Media]] = {
        "movie": Movie,
        "web_show": WebShow,
        "song": Song,
    }

    @classmethod
    def supported_types(cls):
        return tuple(cls._registry.keys())

    @classmethod
    def create(
        cls,
        media_type: str,
        title: str,
        genre: Optional[str] = None,
        release_year: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
        id: Optional[int] = None,
        average_rating: Optional[float] = None,
        review_count: int = 0,
    ) -> Media:
        media_type = media_type.lower().strip()
        try:
            media_cls = cls._registry[media_type]
        except KeyError as exc:
            raise UnknownMediaTypeError(
                f"'{media_type}' is not a supported media type. "
                f"Expected one of: {', '.join(cls.supported_types())}"
            ) from exc

        return media_cls(
            title=title,
            genre=genre,
            release_year=release_year,
            details=details or {},
            id=id,
            average_rating=average_rating,
            review_count=review_count,
        )

    @classmethod
    def from_row(cls, row) -> Media:
        """Build a Media instance straight from a sqlite3.Row (or dict-like)
        produced by MediaRepository queries."""
        import json

        details = row["details"]
        if isinstance(details, str):
            details = json.loads(details) if details else {}

        return cls.create(
            media_type=row["media_type"],
            title=row["title"],
            genre=row["genre"],
            release_year=row["release_year"],
            details=details,
            id=row["id"],
            average_rating=row["average_rating"] if "average_rating" in row.keys() else None,
            review_count=row["review_count"] if "review_count" in row.keys() else 0,
        )
