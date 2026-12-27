import pytest

from app.factories.media_factory import MediaFactory, UnknownMediaTypeError
from app.models.media import Movie, Song, WebShow


def test_creates_movie():
    media = MediaFactory.create("movie", title="Test Movie", genre="Action",
                                 release_year=2020, details={"director": "X", "duration_minutes": 100})
    assert isinstance(media, Movie)
    assert media.media_type == "movie"
    assert "Directed by X" in media.details_summary()


def test_creates_web_show():
    media = MediaFactory.create("web_show", title="Test Show", details={"creator": "Y", "seasons": 2, "episodes": 16})
    assert isinstance(media, WebShow)
    assert media.media_type == "web_show"
    assert "Created by Y" in media.details_summary()


def test_creates_song():
    media = MediaFactory.create("song", title="Test Song", details={"artist": "Z", "album": "Album"})
    assert isinstance(media, Song)
    assert media.media_type == "song"
    assert "By Z" in media.details_summary()


def test_unknown_media_type_raises():
    with pytest.raises(UnknownMediaTypeError):
        MediaFactory.create("podcast", title="Nope")


def test_case_and_whitespace_insensitive():
    media = MediaFactory.create("  MOVIE  ", title="Test")
    assert media.media_type == "movie"


def test_missing_details_fall_back_gracefully():
    media = MediaFactory.create("movie", title="No Details")
    assert "Unknown director" in media.details_summary()


def test_display_info_includes_title_and_id():
    media = MediaFactory.create("song", title="Display Me", id=42, average_rating=4.5, review_count=3)
    info = media.display_info()
    assert "[42]" in info
    assert "Display Me" in info
    assert "4.5/5" in info
