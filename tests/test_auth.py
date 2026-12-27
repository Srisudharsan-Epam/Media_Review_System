import pytest

from app.auth.password_hashing import generate_salt, hash_password, verify_password
from app.auth.session_manager import AuthError, SessionManager


def test_hash_password_is_deterministic_for_same_salt():
    salt = generate_salt()
    assert hash_password("secret", salt) == hash_password("secret", salt)


def test_hash_password_differs_across_salts():
    assert hash_password("secret", generate_salt()) != hash_password("secret", generate_salt())


def test_verify_password_roundtrip():
    salt = generate_salt()
    hashed = hash_password("correct horse battery staple", salt)
    assert verify_password("correct horse battery staple", salt, hashed) is True
    assert verify_password("wrong password", salt, hashed) is False


def test_register_then_login_succeeds(temp_db, temp_session_file):
    manager = SessionManager()
    manager.register("alice", "secret123")

    token = manager.login("alice", "secret123")
    assert token

    current = manager.current_user()
    assert current["username"] == "alice"


def test_register_rejects_duplicate_username(temp_db, temp_session_file):
    manager = SessionManager()
    manager.register("alice", "secret123")
    with pytest.raises(AuthError):
        manager.register("alice", "different-password")


def test_login_with_wrong_password_fails(temp_db, temp_session_file):
    manager = SessionManager()
    manager.register("alice", "secret123")
    with pytest.raises(AuthError):
        manager.login("alice", "wrong-password")


def test_logout_clears_session(temp_db, temp_session_file):
    manager = SessionManager()
    manager.register("alice", "secret123")
    manager.login("alice", "secret123")
    assert manager.current_user() is not None

    manager.logout()
    assert manager.current_user() is None
    assert not temp_session_file.exists()


def test_require_current_user_raises_when_logged_out(temp_db, temp_session_file):
    manager = SessionManager()
    with pytest.raises(AuthError):
        manager.require_current_user()
