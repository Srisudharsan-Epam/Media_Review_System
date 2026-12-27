"""
Review submission.

This is the hinge where several pieces come together on every write:
  1. validate the rating/media,
  2. persist the Review (ReviewRepository),
  3. invalidate the read caches MediaService maintains, and
  4. fire the Observer pattern so favoriting users get a notification.

Both `add_review` (single `--review`) and the multithreaded
`--bulk-review` path funnel through this one method, so the Observer /
cache-invalidation behavior is identical regardless of how the review
arrived.
"""
import config
from app.models.review import Review
from app.observers.review_observer import FavoriteNotifierObserver, LoggingObserver, ReviewSubject
from app.repositories.favorite_repository import FavoriteRepository
from app.repositories.media_repository import MediaRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.review_repository import ReviewRepository
from app.services.media_service import MediaService


class ReviewValidationError(ValueError):
    pass


class ReviewService:
    def __init__(
        self,
        review_repository: ReviewRepository = None,
        media_repository: MediaRepository = None,
        media_service: MediaService = None,
        favorite_repository: FavoriteRepository = None,
        notification_repository: NotificationRepository = None,
    ):
        self._reviews = review_repository or ReviewRepository()
        self._media_repo = media_repository or MediaRepository()
        self._media_service = media_service or MediaService(self._media_repo)
        self._favorites = favorite_repository or FavoriteRepository()
        self._notifications = notification_repository or NotificationRepository()

        self._subject = ReviewSubject()
        self._subject.attach(FavoriteNotifierObserver(self._favorites, self._notifications))
        self._subject.attach(LoggingObserver(config.LOG_DIR / "reviews.log"))

    def add_review(self, media_id: int, user_id: int, rating: int, comment: str) -> Review:
        rating = int(rating)
        if not (1 <= rating <= 5):
            raise ReviewValidationError("Rating must be an integer between 1 and 5.")

        media = self._media_repo.get_by_id(media_id)
        if media is None:
            raise ReviewValidationError(f"No media found with id {media_id}.")

        review = self._reviews.add(Review(media_id=media_id, user_id=user_id, rating=rating, comment=comment or ""))

        # Writes change the ratings picture, so cached reads must drop.
        self._media_service.invalidate_caches()

        # Observer pattern: notify anyone who favorited this media.
        self._subject.notify(review, media.title)

        return review

    def get_reviews_for_media(self, media_id: int):
        """Returns (media, reviews) for display -- e.g. the `--reviews`
        CLI command, so people can read what others said, not just the
        aggregate rating shown by --list/--search/--top-rated."""
        media = self._media_repo.get_by_id(media_id)
        if media is None:
            raise ReviewValidationError(f"No media found with id {media_id}.")
        reviews = self._reviews.get_for_media(media_id)
        return media, reviews
