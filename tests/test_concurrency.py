import pytest

from app.concurrency.bulk_review_processor import _parse_line, process_bulk_reviews
from app.factories.media_factory import MediaFactory
from app.repositories.media_repository import MediaRepository
from app.repositories.review_repository import ReviewRepository
from app.repositories.user_repository import UserRepository


def test_parse_line_basic():
    assert _parse_line(1, "3, 5, Great movie") == (3, 5, "Great movie")


def test_parse_line_quoted_comment_with_commas():
    assert _parse_line(1, '3, 5, "Great, great movie"') == (3, 5, "Great, great movie")


def test_parse_line_skips_blank_and_comments():
    assert _parse_line(1, "") is None
    assert _parse_line(1, "   ") is None
    assert _parse_line(1, "# a comment line") is None


def test_parse_line_skips_header_row():
    assert _parse_line(1, "media_id, rating, comment") is None


def test_parse_line_rejects_too_few_fields():
    with pytest.raises(ValueError):
        _parse_line(1, "only_one_field")


@pytest.fixture()
def bulk_env(temp_db, fresh_cache, monkeypatch):
    from app.cache import cache_manager as cache_module
    monkeypatch.setattr(cache_module.CacheManager, "instance", classmethod(lambda cls: fresh_cache))

    user = UserRepository().create("bulk_user", "h", "s")
    media_repo = MediaRepository()
    media_ids = [
        media_repo.create(MediaFactory.create("movie", title=f"Bulk Movie {i}")).id
        for i in range(5)
    ]
    return {"user": user, "media_ids": media_ids}


def test_process_bulk_reviews_runs_concurrently_and_saves_all_valid_lines(bulk_env, tmp_path):
    lines = [f"{media_id}, 4, Bulk comment {media_id}" for media_id in bulk_env["media_ids"]]
    bulk_file = tmp_path / "bulk.txt"
    bulk_file.write_text("\n".join(lines), encoding="utf-8")

    results = process_bulk_reviews(str(bulk_file), bulk_env["user"].id, max_workers=4)

    assert len(results) == len(lines)
    assert all(r.success for r in results)

    saved_reviews = ReviewRepository().get_for_user(bulk_env["user"].id)
    assert len(saved_reviews) == len(lines)


def test_process_bulk_reviews_isolates_bad_lines(bulk_env, tmp_path):
    good_media_id = bulk_env["media_ids"][0]
    lines = [
        f"{good_media_id}, 5, all good",
        "999999, 3, media does not exist",
        f"{good_media_id}, 9, rating out of range",
        "not_a_number, 3, bad media id",
    ]
    bulk_file = tmp_path / "bulk_mixed.txt"
    bulk_file.write_text("\n".join(lines), encoding="utf-8")

    results = process_bulk_reviews(str(bulk_file), bulk_env["user"].id, max_workers=4)

    results_by_line = {r.line_number: r for r in results}
    assert results_by_line[1].success is True
    assert results_by_line[2].success is False
    assert results_by_line[3].success is False
    assert results_by_line[4].success is False

    saved_reviews = ReviewRepository().get_for_user(bulk_env["user"].id)
    assert len(saved_reviews) == 1


def test_process_bulk_reviews_missing_file_raises(bulk_env):
    with pytest.raises(FileNotFoundError):
        process_bulk_reviews("/no/such/file.txt", bulk_env["user"].id)
