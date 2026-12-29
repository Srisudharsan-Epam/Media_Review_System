import pytest

from app.factories.media_factory import MediaFactory
from app.models.review import Review
from app.repositories.favorite_repository import FavoriteRepository
from app.repositories.media_repository import MediaRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.review_repository import ReviewRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository


@pytest.fixture()
def seeded_user(temp_db):
    user = UserRepository().create("repo_user", "hash", "salt")
    return user


@pytest.fixture()
def seeded_media(temp_db):
    movie = MediaFactory.create("movie", title="Repo Movie", genre="Action",
                                 release_year=2022, details={"director": "D"})
    return MediaRepository().create(movie)


def test_media_create_and_get_by_id(seeded_media):
    fetched = MediaRepository().get_by_id(seeded_media.id)
    assert fetched.title == "Repo Movie"
    assert fetched.media_type == "movie"
    assert fetched.review_count == 0


def test_media_search_by_title_is_case_insensitive(seeded_media):
    results = MediaRepository().search_by_title("repo")
    assert len(results) == 1
    assert results[0].id == seeded_media.id


def test_media_top_rated_excludes_unreviewed(seeded_media, seeded_user):
    assert MediaRepository().get_top_rated(10) == []
    ReviewRepository().add(Review(media_id=seeded_media.id, user_id=seeded_user.id, rating=5, comment="great"))
    top = MediaRepository().get_top_rated(10)
    assert len(top) == 1
    assert top[0].average_rating == 5.0


def test_user_list_all_is_empty_then_returns_created_users_in_order(temp_db):
    repo = UserRepository()
    assert repo.list_all() == []

    repo.create("alice", "hashed", "salty")
    repo.create("bob", "hashed2", "salty2")

    users = repo.list_all()
    assert [u.username for u in users] == ["alice", "bob"]


def test_user_create_and_lookup(temp_db):
    repo = UserRepository()
    created = repo.create("alice", "hashed", "salty")
    by_name = repo.get_by_username("alice")
    by_id = repo.get_by_id(created.id)
    assert by_name.id == created.id
    assert by_id.username == "alice"
    assert repo.exists(created.id) is True
    assert repo.exists(999999) is False


def test_review_add_and_get_for_media(seeded_media, seeded_user):
    review_repo = ReviewRepository()
    saved = review_repo.add(Review(media_id=seeded_media.id, user_id=seeded_user.id, rating=4, comment="solid"))
    assert saved.id is not None

    reviews = review_repo.get_for_media(seeded_media.id)
    assert len(reviews) == 1
    assert reviews[0].username == "repo_user"
    assert review_repo.average_rating_for_media(seeded_media.id) == 4.0


def test_favorite_add_is_idempotent(seeded_media, seeded_user):
    favorites = FavoriteRepository()
    assert favorites.add(seeded_user.id, seeded_media.id) is True
    assert favorites.add(seeded_user.id, seeded_media.id) is False
    assert favorites.get_user_ids_favoriting(seeded_media.id) == [seeded_user.id]
    assert favorites.get_media_ids_for_user(seeded_user.id) == [seeded_media.id]


def test_notification_create_and_mark_read(seeded_media, seeded_user):
    notifications = NotificationRepository()
    notification_id = notifications.create(seeded_user.id, seeded_media.id, None, "hello")
    assert notifications.count_unread_for_user(seeded_user.id) == 1

    notifications.mark_read([notification_id])
    assert notifications.count_unread_for_user(seeded_user.id) == 0


def test_session_create_and_validate(seeded_user):
    sessions = SessionRepository()
    sessions.create("tok123", seeded_user.id)
    assert sessions.get_valid_user_id("tok123") == seeded_user.id

    sessions.delete("tok123")
    assert sessions.get_valid_user_id("tok123") is None


def test_session_expired_token_is_rejected(temp_db, seeded_user, monkeypatch):
    import config
    monkeypatch.setattr(config, "SESSION_TTL_HOURS", -1)  # already expired on creation
    sessions = SessionRepository()
    sessions.create("expired-tok", seeded_user.id)
    assert sessions.get_valid_user_id("expired-tok") is None
