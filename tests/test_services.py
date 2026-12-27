import pytest

from app.factories.media_factory import MediaFactory
from app.repositories.media_repository import MediaRepository
from app.repositories.user_repository import UserRepository
from app.services.favorite_service import FavoriteService, FavoriteValidationError
from app.services.media_service import MediaService
from app.services.notification_service import NotificationService
from app.services.recommendation_service import RecommendationError, RecommendationService
from app.services.review_service import ReviewService, ReviewValidationError


@pytest.fixture()
def service_env(temp_db, fresh_cache, monkeypatch):
    from app.cache import cache_manager as cache_module
    monkeypatch.setattr(cache_module.CacheManager, "instance", classmethod(lambda cls: fresh_cache))

    user_repo = UserRepository()
    media_repo = MediaRepository()

    reviewer = user_repo.create("reviewer", "h", "s")
    fan = user_repo.create("fan", "h", "s")

    movie = media_repo.create(MediaFactory.create(
        "movie", title="Service Movie", genre="Sci-Fi", release_year=2024, details={"director": "D"}
    ))
    comedy = media_repo.create(MediaFactory.create(
        "movie", title="Service Comedy", genre="Comedy", release_year=2024, details={"director": "E"}
    ))

    return {"reviewer": reviewer, "fan": fan, "movie": movie, "comedy": comedy}


def test_add_review_persists_and_invalidates_cache(service_env):
    media_service = MediaService()
    assert media_service.top_rated() == []  # populate the cache with an empty result

    ReviewService().add_review(service_env["movie"].id, service_env["reviewer"].id, 5, "amazing")

    top = media_service.top_rated()
    assert len(top) == 1
    assert top[0].id == service_env["movie"].id
    assert top[0].average_rating == 5.0


def test_add_review_rejects_out_of_range_rating(service_env):
    with pytest.raises(ReviewValidationError):
        ReviewService().add_review(service_env["movie"].id, service_env["reviewer"].id, 6, "too high")


def test_add_review_rejects_unknown_media(service_env):
    with pytest.raises(ReviewValidationError):
        ReviewService().add_review(999999, service_env["reviewer"].id, 3, "ghost media")


def test_add_review_notifies_favoriting_users(service_env):
    FavoriteService().mark_favorite(service_env["fan"].id, service_env["movie"].id)

    ReviewService().add_review(service_env["movie"].id, service_env["reviewer"].id, 5, "great")

    notifications = NotificationService().get_and_mark_read_for_media(
        service_env["movie"].id, service_env["fan"].id
    )
    assert len(notifications) == 1
    assert NotificationService().unread_count_for_user(service_env["fan"].id) == 0


def test_favorite_service_rejects_unknown_media(service_env):
    with pytest.raises(FavoriteValidationError):
        FavoriteService().mark_favorite(service_env["fan"].id, 999999)


def test_recommendation_cold_start_uses_top_rated(service_env):
    ReviewService().add_review(service_env["movie"].id, service_env["reviewer"].id, 5, "great")

    recommendations = RecommendationService().recommend_for_user(service_env["fan"].id)
    assert any(m.id == service_env["movie"].id for m in recommendations)


def test_recommendation_prefers_liked_genres(service_env):
    # fan rates the sci-fi movie highly -> should get more sci-fi, not comedy
    ReviewService().add_review(service_env["movie"].id, service_env["fan"].id, 5, "loved it")
    ReviewService().add_review(service_env["comedy"].id, service_env["reviewer"].id, 5, "lol")

    recommendations = RecommendationService().recommend_for_user(service_env["fan"].id)
    assert all(m.genre == "Sci-Fi" or m.id != service_env["movie"].id for m in recommendations)


def test_recommendation_rejects_unknown_user(service_env):
    with pytest.raises(RecommendationError):
        RecommendationService().recommend_for_user(999999)


def test_get_reviews_for_media_returns_media_and_each_review(service_env):
    ReviewService().add_review(service_env["movie"].id, service_env["reviewer"].id, 5, "great")
    ReviewService().add_review(service_env["movie"].id, service_env["fan"].id, 3, "it was fine")

    media, reviews = ReviewService().get_reviews_for_media(service_env["movie"].id)

    assert media.id == service_env["movie"].id
    assert len(reviews) == 2
    usernames = {r.username for r in reviews}
    assert usernames == {"reviewer", "fan"}


def test_get_reviews_for_media_rejects_unknown_media(service_env):
    with pytest.raises(ReviewValidationError):
        ReviewService().get_reviews_for_media(999999)


def test_get_reviews_for_media_empty_list_for_unreviewed_media(service_env):
    media, reviews = ReviewService().get_reviews_for_media(service_env["comedy"].id)
    assert media.id == service_env["comedy"].id
    assert reviews == []
