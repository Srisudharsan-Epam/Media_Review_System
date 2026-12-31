"""--review asks for the details, or takes them on the command line."""
import pytest

import config
import media_review
from app.repositories.review_repository import ReviewRepository


@pytest.fixture()
def answer(temp_db, temp_session_file, fresh_cache, tmp_path, monkeypatch):
    """Sets what the user types at each prompt."""
    monkeypatch.setattr(config, "LOG_DIR", tmp_path)

    def _answer(*answers):
        typed = iter(answers)
        monkeypatch.setattr("builtins.input", lambda prompt="": next(typed))

    _answer()  # any unexpected prompt fails the test
    return _answer


@pytest.fixture()
def logged_in(answer):
    media_review.session_manager.register("alice", "secret123")
    media_review.session_manager.login("alice", "secret123")


def _saved():
    return [(r.media_id, r.rating, r.comment) for r in ReviewRepository().get_for_media(1)]


def test_review_with_prompts(logged_in, answer, capsys):
    answer("1", "5", "Great, really great")
    assert media_review.main(["--review"]) == 0
    assert _saved() == [(1, 5, "Great, really great")]
    assert "The Last Horizon" in capsys.readouterr().out


def test_comment_can_be_left_empty(logged_in, answer):
    answer("1", "4", "")
    assert media_review.main(["--review"]) == 0
    assert _saved() == [(1, 4, "")]


def test_review_on_one_line_still_works(logged_in):
    assert media_review.main(["--review", "1", "3", "Decent"]) == 0
    assert _saved() == [(1, 3, "Decent")]


@pytest.mark.parametrize("answers, message", [
    (("abc",), "Media ID must be a whole number"),
    (("999",), "No media found with id 999"),
    (("1", "good"), "Rating must be a whole number"),
    (("1", "6"), "Rating must be between 1 and 5"),
])
def test_bad_answers_stop_before_the_next_question(logged_in, answer, capsys, answers, message):
    answer(*answers)
    assert media_review.main(["--review"]) == 1
    assert message in capsys.readouterr().err
    assert _saved() == []


def test_missing_values_are_explained(logged_in, capsys):
    assert media_review.main(["--review", "1", "5"]) == 1
    assert "all three values" in capsys.readouterr().err


def test_login_is_checked_before_asking_anything(answer, capsys):
    assert media_review.main(["--review"]) == 1
    assert "must be logged in" in capsys.readouterr().err
