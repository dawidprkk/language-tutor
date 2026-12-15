import pytest

from tutor_agent.main import settings_from_env
from tutor_core.levels import Level


def test_defaults_to_english_a1(monkeypatch):
    monkeypatch.delenv("TUTOR_LANGUAGE", raising=False)
    monkeypatch.delenv("TUTOR_LEVEL", raising=False)
    language, level = settings_from_env()
    assert (language.code, level) == ("en", Level.A1)


def test_reads_language_and_level(monkeypatch):
    monkeypatch.setenv("TUTOR_LANGUAGE", "PT-br")
    monkeypatch.setenv("TUTOR_LEVEL", "b1")
    language, level = settings_from_env()
    assert (language.code, level) == ("pt-BR", Level.B1)


def test_unknown_language_is_an_error(monkeypatch):
    monkeypatch.setenv("TUTOR_LANGUAGE", "xx")
    with pytest.raises(ValueError, match="xx"):
        settings_from_env()
