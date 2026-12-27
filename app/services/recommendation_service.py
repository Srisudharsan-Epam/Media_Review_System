"""
Content-based recommendations.

Heuristic: look at the genres the user has rated highly (>= 4) in the
past; recommend the top-rated media in those genres they haven't
reviewed yet. Falls back to the overall top-rated list for a new user
with no review history, so --recommend never returns empty for an
existing user.
"""
from typing import List

import config
from app.models.media import Media
from app.repositories.media_repository import MediaRepository
from app.repositories.review_repository import ReviewRepository
from app.repositories.user_repository import UserRepository


class RecommendationError(ValueError):
    pass


class RecommendationService:
    def __init__(
        self,
        media_repository: MediaRepository = None,
        review_repository: ReviewRepository = None,
        user_repository: UserRepository = None,
    ):
        self._media_repo = media_repository or MediaRepository()
        self._review_repo = review_repository or ReviewRepository()
        self._user_repo = user_repository or UserRepository()

    def recommend_for_user(self, user_id: int, limit: int = None) -> List[Media]:
        if not self._user_repo.exists(user_id):
            raise RecommendationError(f"No user found with id {user_id}.")

        limit = limit or config.RECOMMEND_LIMIT
        user_reviews = self._review_repo.get_for_user(user_id)
        reviewed_media_ids = [r.media_id for r in user_reviews]

        liked_genres = set()
        for review in user_reviews:
            if review.rating >= 4:
                media = self._media_repo.get_by_id(review.media_id)
                if media and media.genre:
                    liked_genres.add(media.genre)

        if liked_genres:
            recommendations = self._media_repo.get_by_genres(
                list(liked_genres), reviewed_media_ids, limit
            )
            if recommendations:
                return recommendations

        # Cold start / no genre match: fall back to overall top-rated,
        # still excluding anything the user already reviewed.
        top_rated = self._media_repo.get_top_rated(limit + len(reviewed_media_ids))
        filtered = [m for m in top_rated if m.id not in reviewed_media_ids]
        return filtered[:limit]
