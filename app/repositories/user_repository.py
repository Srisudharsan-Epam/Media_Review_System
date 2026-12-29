from typing import List, Optional

from app.database.connection import session_scope
from app.models.user import User


class UserRepository:
    def list_all(self) -> List[User]:
        with session_scope() as conn:
            rows = conn.execute("SELECT * FROM users ORDER BY id").fetchall()
            return [self._row_to_user(row) for row in rows]

    def create(self, username: str, password_hash: str, salt: str) -> User:
        with session_scope() as conn:
            cursor = conn.execute(
                "INSERT INTO users (username, password_hash, salt) VALUES (?, ?, ?)",
                (username, password_hash, salt),
            )
            return User(
                id=cursor.lastrowid,
                username=username,
                password_hash=password_hash,
                salt=salt,
            )

    def get_by_username(self, username: str) -> Optional[User]:
        with session_scope() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE username = ?", (username,)
            ).fetchone()
            return self._row_to_user(row) if row else None

    def get_by_id(self, user_id: int) -> Optional[User]:
        with session_scope() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return self._row_to_user(row) if row else None

    def exists(self, user_id: int) -> bool:
        with session_scope() as conn:
            row = conn.execute("SELECT 1 FROM users WHERE id = ?", (user_id,)).fetchone()
            return row is not None

    @staticmethod
    def _row_to_user(row) -> User:
        return User(
            id=row["id"],
            username=row["username"],
            password_hash=row["password_hash"],
            salt=row["salt"],
            created_at=row["created_at"],
        )
