from typing import List, Optional

from app.repositories.notification_repository import NotificationRepository


class NotificationService:
    def __init__(self, notification_repository: NotificationRepository = None):
        self._notifications = notification_repository or NotificationRepository()

    def get_and_mark_read_for_media(self, media_id: int, user_id: Optional[int]) -> List[dict]:
        notifications = self._notifications.get_for_media(media_id, user_id)
        self._notifications.mark_read([n["id"] for n in notifications])
        return notifications

    def unread_count_for_user(self, user_id: int) -> int:
        return self._notifications.count_unread_for_user(user_id)
