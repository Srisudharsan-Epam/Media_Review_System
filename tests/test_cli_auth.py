"""--register and --login ask for credentials after the command is run."""
import pytest

import media_review
from app.repositories.user_repository import UserRepository


@pytest.fixture()
def answer(temp_db, temp_session_file, monkeypatch):
    """Sets what the user types at the username and password prompts."""

    def _answer(username, *passwords):
        typed = iter(passwords)
        monkeypatch.setattr("builtins.input", lambda prompt="": username)
        monkeypatch.setattr(media_review.getpass, "getpass", lambda prompt="": next(typed))

    return _answer


def test_register_then_login_with_prompts(answer, capsys):
    answer("alice", "p$ss word#1", "p$ss word#1")
    assert media_review.main(["--register"]) == 0

    answer("alice", "p$ss word#1")
    assert media_review.main(["--login"]) == 0

    assert media_review.session_manager.current_user()["username"] == "alice"
    assert "p$ss word#1" not in capsys.readouterr().out


def test_register_rejects_mismatched_passwords(answer, capsys):
    answer("alice", "secret123", "secret124")
    assert media_review.main(["--register"]) == 1
    assert "do not match" in capsys.readouterr().err
    assert UserRepository().list_all() == []


def test_login_rejects_wrong_password(answer, capsys):
    answer("alice", "secret123", "secret123")
    media_review.main(["--register"])

    answer("alice", "wrong")
    assert media_review.main(["--login"]) == 1
    assert "Invalid username or password" in capsys.readouterr().err
    assert media_review.session_manager.current_user() is None


@pytest.mark.parametrize("username, password", [("   ", "secret123"), ("alice", "")])
def test_empty_username_or_password_is_rejected(answer, capsys, username, password):
    answer(username, password)
    assert media_review.main(["--login"]) == 1
    assert "cannot be empty" in capsys.readouterr().err


def test_ctrl_c_at_the_prompt_cancels_cleanly(answer, monkeypatch, capsys):
    def _interrupt(prompt=""):
        raise KeyboardInterrupt

    answer("alice")
    monkeypatch.setattr(media_review.getpass, "getpass", _interrupt)
    assert media_review.main(["--login"]) == 1
    assert "Cancelled" in capsys.readouterr().err


def test_credentials_on_the_command_line_are_no_longer_accepted(temp_db):
    with pytest.raises(SystemExit):
        media_review.main(["--login", "alice", "secret123"])
