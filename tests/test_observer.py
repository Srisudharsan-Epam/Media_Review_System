from app.models.review import Review
from app.observers.review_observer import FavoriteNotifierObserver, LoggingObserver, ReviewObserver, ReviewSubject


class _RecordingObserver(ReviewObserver):
    def __init__(self):
        self.calls = []

    def update(self, review, media_title):
        self.calls.append((review.id, media_title))


def test_subject_notifies_attached_observers():
    subject = ReviewSubject()
    observer = _RecordingObserver()
    subject.attach(observer)

    review = Review(id=1, media_id=5, user_id=1, rating=5, comment="great")
    subject.notify(review, "Some Title")

    assert observer.calls == [(1, "Some Title")]


def test_detached_observer_is_not_notified():
    subject = ReviewSubject()
    observer = _RecordingObserver()
    subject.attach(observer)
    subject.detach(observer)

    subject.notify(Review(id=1, media_id=5, user_id=1, rating=5, comment=""), "Title")

    assert observer.calls == []


def test_attaching_same_observer_twice_only_fires_once():
    subject = ReviewSubject()
    observer = _RecordingObserver()
    subject.attach(observer)
    subject.attach(observer)

    subject.notify(Review(id=1, media_id=5, user_id=1, rating=5, comment=""), "Title")

    assert observer.calls == [(1, "Title")]


class _FakeFavoriteRepo:
    def __init__(self, fan_ids):
        self._fan_ids = fan_ids

    def get_user_ids_favoriting(self, media_id):
        return self._fan_ids


class _FakeNotificationRepo:
    def __init__(self):
        self.created = []

    def create(self, user_id, media_id, review_id, message):
        self.created.append((user_id, media_id, review_id, message))
        return len(self.created)


def test_favorite_notifier_skips_the_reviewer_themselves():
    fake_favorites = _FakeFavoriteRepo(fan_ids=[1, 2, 3])
    fake_notifications = _FakeNotificationRepo()
    observer = FavoriteNotifierObserver(fake_favorites, fake_notifications)

    review = Review(id=10, media_id=99, user_id=2, rating=4, comment="nice")
    observer.update(review, "Favorite Movie")

    notified_user_ids = [call[0] for call in fake_notifications.created]
    assert notified_user_ids == [1, 3]
    assert "Favorite Movie" in fake_notifications.created[0][3]


def test_logging_observer_appends_a_line(tmp_path):
    log_path = tmp_path / "nested" / "reviews.log"
    observer = LoggingObserver(log_path)

    review = Review(id=7, media_id=3, user_id=1, rating=5, comment="wow")
    observer.update(review, "Logged Title")

    content = log_path.read_text(encoding="utf-8")
    assert "review_id=7" in content
    assert "Logged Title" in content
