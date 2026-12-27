from app.repositories.favorite_repository import FavoriteRepository
from app.repositories.media_repository import MediaRepository


class FavoriteValidationError(ValueError):
    pass


class FavoriteService:
    def __init__(self, favorite_repository: FavoriteRepository = None, media_repository: MediaRepository = None):
        self._favorites = favorite_repository or FavoriteRepository()
        self._media_repo = media_repository or MediaRepository()

    def mark_favorite(self, user_id: int, media_id: int) -> bool:
        if not self._media_repo.exists(media_id):
            raise FavoriteValidationError(f"No media found with id {media_id}.")
        return self._favorites.add(user_id, media_id)
