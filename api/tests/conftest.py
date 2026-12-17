import pytest


@pytest.fixture(autouse=True)
def under_daily_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Route tests use a fake connection, so the daily limit checks pass by default."""
    monkeypatch.setattr("tutor_api.lessons.check_story_limit", lambda *a: None)
    monkeypatch.setattr("tutor_api.lessons.check_guess_limit", lambda *a: None)
