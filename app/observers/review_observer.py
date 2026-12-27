"""
Observer Pattern for review notifications.

ReviewSubject is the Observable: ReviewService calls `notify()` right
after a review is persisted. Observers decide what, if anything, to do
with that event. There is no pub-sub broker involved (per the project
spec) -- this is a synchronous, in-process notification step that runs
during the same CLI invocation that created the review. The actual
"alert" a user sees is the notifications table, which `--notification`
(and the startup banner) reads back on a later CLI invocation.
"""
from abc import ABC, abstractmethod
from typing import List

from app.models.review import Review


class ReviewObserver(ABC):
    @abstractmethod
    def update(self, review: Review, media_title: str) -> None:
        """Called by the subject right after a review is saved."""


class ReviewSubject:
    def __init__(self):
        self._observers: List[ReviewObserver] = []

    def attach(self, observer: ReviewObserver) -> None:
        if observer not in self._observers:
            self._observers.append(observer)

    def detach(self, observer: ReviewObserver) -> None:
        if observer in self._observers:
            self._observers.remove(observer)

    def notify(self, review: Review, media_title: str) -> None:
        for observer in self._observers:
            observer.update(review, media_title)


class FavoriteNotifierObserver(ReviewObserver):
    """Creates a Notification row for every user who has favorited the
    media being reviewed (except the reviewer themselves)."""

    def __init__(self, favorite_repository, notification_repository):
        self._favorites = favorite_repository
        self._notifications = notification_repository

    def update(self, review: Review, media_title: str) -> None:
        fan_ids = self._favorites.get_user_ids_favoriting(review.media_id)
        for user_id in fan_ids:
            if user_id == review.user_id:
                continue
            message = (
                f"New {review.rating}/5 review posted for your favorite "
                f"'{media_title}': \"{review.comment}\""
            )
            self._notifications.create(user_id, review.media_id, review.id, message)


class LoggingObserver(ReviewObserver):
    """Lightweight secondary observer: appends a line to logs/reviews.log.
    Demonstrates that the subject supports multiple independent observers."""

    def __init__(self, log_path):
        self._log_path = log_path

    def update(self, review: Review, media_title: str) -> None:
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._log_path, "a", encoding="utf-8") as fh:
            fh.write(
                f"review_id={review.id} media_id={review.media_id} "
                f"media_title={media_title!r} user_id={review.user_id} "
                f"rating={review.rating}\n"
            )
