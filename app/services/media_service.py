"""Read-side operations on the media catalog, backed by CacheManager so
repeated --list/--search/--top-rated calls don't keep hitting SQLite."""
from typing import List

import config
from app.cache.cache_manager import CacheManager
from app.models.media import Media
from app.repositories.media_repository import MediaRepository

_LIST_CACHE_KEY = "media:list"
_TOP_RATED_PREFIX = "media:top_rated"
_SEARCH_PREFIX = "media:search:"


class MediaService:
    def __init__(self, media_repository: MediaRepository = None, cache: CacheManager = None):
        self._media_repo = media_repository or MediaRepository()
        self._cache = cache or CacheManager.instance()

    def list_all(self) -> List[Media]:
        cached = self._cache.get_json(_LIST_CACHE_KEY)
        if cached is not None:
            return [self._media_from_cached(item) for item in cached]
        media_list = self._media_repo.get_all()
        self._cache.set_json(_LIST_CACHE_KEY, [self._media_to_cacheable(m) for m in media_list])
        return media_list

    def search_by_title(self, title_query: str) -> List[Media]:
        cache_key = f"{_SEARCH_PREFIX}{title_query.lower()}"
        cached = self._cache.get_json(cache_key)
        if cached is not None:
            return [self._media_from_cached(item) for item in cached]
        results = self._media_repo.search_by_title(title_query)
        self._cache.set_json(cache_key, [self._media_to_cacheable(m) for m in results])
        return results

    def top_rated(self, limit: int = None) -> List[Media]:
        limit = limit or config.TOP_RATED_LIMIT
        cache_key = f"{_TOP_RATED_PREFIX}:{limit}"
        cached = self._cache.get_json(cache_key)
        if cached is not None:
            return [self._media_from_cached(item) for item in cached]
        results = self._media_repo.get_top_rated(limit)
        self._cache.set_json(cache_key, [self._media_to_cacheable(m) for m in results])
        return results

    def get_by_id(self, media_id: int):
        return self._media_repo.get_by_id(media_id)

    def invalidate_caches(self) -> None:
        """Called whenever a review changes the ratings data underlying
        the cached reads above."""
        self._cache.invalidate_prefix(_LIST_CACHE_KEY)
        self._cache.invalidate_prefix(_TOP_RATED_PREFIX)
        self._cache.invalidate_prefix(_SEARCH_PREFIX)

    @staticmethod
    def _media_to_cacheable(media: Media) -> dict:
        return {
            "id": media.id,
            "media_type": media.media_type,
            "title": media.title,
            "genre": media.genre,
            "release_year": media.release_year,
            "details": media.details,
            "average_rating": media.average_rating,
            "review_count": media.review_count,
        }

    @staticmethod
    def _media_from_cached(item: dict) -> Media:
        from app.factories.media_factory import MediaFactory

        return MediaFactory.create(
            media_type=item["media_type"],
            title=item["title"],
            genre=item["genre"],
            release_year=item["release_year"],
            details=item["details"],
            id=item["id"],
            average_rating=item["average_rating"],
            review_count=item["review_count"],
        )
