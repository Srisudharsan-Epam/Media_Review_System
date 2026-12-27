"""
Media domain models.

`Media` is the abstract product interface that the Factory Pattern
(see app/factories/media_factory.py) builds concrete instances of.
Each media type knows how to render its own type-specific summary line,
so callers (services/CLI) never need to branch on media_type themselves.
"""
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class Media(ABC):
    title: str
    genre: Optional[str] = None
    release_year: Optional[int] = None
    details: Dict[str, Any] = field(default_factory=dict)
    id: Optional[int] = None
    average_rating: Optional[float] = None
    review_count: int = 0

    @property
    @abstractmethod
    def media_type(self) -> str:
        """Short machine-readable discriminator, matches the DB column."""

    @abstractmethod
    def details_summary(self) -> str:
        """Human-readable, type-specific detail string (director, artist, ...)."""

    def display_info(self) -> str:
        rating = f"{self.average_rating:.1f}/5" if self.average_rating is not None else "N/A"
        return (
            f"[{self.id}] ({self.media_type}) {self.title} ({self.release_year or '—'}) "
            f"- {self.genre or 'Unclassified'} | {self.details_summary()} "
            f"| Rating: {rating} ({self.review_count} review(s))"
        )

    def details_json(self) -> str:
        return json.dumps(self.details)


@dataclass
class Movie(Media):
    @property
    def media_type(self) -> str:
        return "movie"

    def details_summary(self) -> str:
        director = self.details.get("director", "Unknown director")
        duration = self.details.get("duration_minutes")
        duration_str = f"{duration} min" if duration else "duration N/A"
        return f"Directed by {director}, {duration_str}"


@dataclass
class WebShow(Media):
    @property
    def media_type(self) -> str:
        return "web_show"

    def details_summary(self) -> str:
        creator = self.details.get("creator", "Unknown creator")
        seasons = self.details.get("seasons", "?")
        episodes = self.details.get("episodes", "?")
        return f"Created by {creator}, {seasons} season(s)/{episodes} episode(s)"


@dataclass
class Song(Media):
    @property
    def media_type(self) -> str:
        return "song"

    def details_summary(self) -> str:
        artist = self.details.get("artist", "Unknown artist")
        album = self.details.get("album")
        album_str = f", album '{album}'" if album else ""
        return f"By {artist}{album_str}"
