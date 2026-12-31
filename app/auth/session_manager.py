"""
Local session management for the CLI.

Since the CLI is a short-lived process invoked fresh each time, "being
logged in" is modeled as: a session row in SQLite (token -> user_id,
expiry) plus a small local file that remembers which token belongs to
*this* machine/checkout, the same way a browser cookie would. `--login`
writes the file, `--logout` removes it, and every command that needs to
know "who is running this" reads it back via `get_current_user_id()`.
"""
import json
import secrets
from typing import Optional

import config
from app.auth.password_hashing import generate_salt, hash_password, verify_password
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository


class AuthError(Exception):
    pass


class SessionManager:
    def __init__(self):
        self._users = UserRepository()
        self._sessions = SessionRepository()

    # --- account management -------------------------------------------------
    def register(self, username: str, password: str):
        username = username.strip()
        if not username or not password:
            raise AuthError("Username and password cannot be empty.")
        if self._users.get_by_username(username):
            raise AuthError(f"Username '{username}' is already taken.")
        salt = generate_salt()
        password_hash = hash_password(password, salt)
        return self._users.create(username, password_hash, salt)

    def login(self, username: str, password: str) -> str:
        user = self._users.get_by_username(username.strip())
        if not user or not verify_password(password, user.salt, user.password_hash):
            raise AuthError("Invalid username or password.")
        token = secrets.token_hex(24)
        self._sessions.create(token, user.id)
        self._write_session_file(token, user.id, user.username)
        return token

    def logout(self) -> None:
        session = self._read_session_file()
        if session:
            self._sessions.delete(session["token"])
        if config.SESSION_FILE.exists():
            config.SESSION_FILE.unlink()

    # --- reading the active session -----------------------------------------
    def current_user(self) -> Optional[dict]:
        session = self._read_session_file()
        if not session:
            return None
        user_id = self._sessions.get_valid_user_id(session["token"])
        if user_id is None:
            return None
        return {"user_id": user_id, "username": session["username"]}

    def require_current_user(self) -> dict:
        user = self.current_user()
        if user is None:
            raise AuthError("You must be logged in. Run: python media_review.py --login")
        return user

    # --- local session file --------------------------------------------------
    def _write_session_file(self, token: str, user_id: int, username: str) -> None:
        config.SESSION_FILE.write_text(
            json.dumps({"token": token, "user_id": user_id, "username": username}),
            encoding="utf-8",
        )

    def _read_session_file(self) -> Optional[dict]:
        if not config.SESSION_FILE.exists():
            return None
        try:
            return json.loads(config.SESSION_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
