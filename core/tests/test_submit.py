import os
import uuid
from unittest.mock import MagicMock, patch

import psycopg
import pytest

from tutor_core import submit
from tutor_core.guesses import list_guesses
from tutor_core.judge import Verdict
from tutor_core.lessons import sample_lesson, sample_word
from tutor_core.profiles import Profile, set_native_language
from tutor_core.submit import submit_sample_guess

USER = uuid.uuid4()


class FakeProvider:
    def __init__(self, reply: str = "VERDICT: close\nEXPLANATION: Nearly.") -> None:
        self.reply = reply
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.reply


def first_word_index(language: str = "es") -> int:
    return next(i for i, t in enumerate(sample_lesson(language).tokens) if t.is_word)


def run(guess, provider, native=None, language="es"):
    idx = first_word_index(language)
    with (
        patch.object(submit, "get_profile", return_value=Profile(USER, native)),
        patch.object(submit, "save_guess") as save,
    ):
        result = submit_sample_guess(MagicMock(), USER, language, idx, guess, provider)
    return result, save


@pytest.mark.parametrize("guess", ["", "   ", "\n"])
def test_empty_guess_rejected(guess):
    with pytest.raises(ValueError):
        run(guess, FakeProvider())


def test_exact_match_skips_provider():
    info = sample_word("es", first_word_index())
    provider = FakeProvider()
    result, save = run(info.translation, provider)
    assert provider.prompts == []
    assert result.verdict == Verdict.RIGHT
    assert result.word == info.word
    assert result.lemma == info.lemma
    assert result.translation == info.translation
    assert result.context == info.context
    save.assert_called_once()


def test_non_exact_uses_provider_verdict():
    provider = FakeProvider()
    result, save = run("zzzz", provider)
    assert result.verdict == Verdict.CLOSE
    assert result.explanation == "Nearly."
    assert len(provider.prompts) == 1
    assert save.call_args.args[-2:] == (Verdict.CLOSE, "Nearly.")


def test_prompt_language_follows_profile():
    german = FakeProvider()
    run("zzzz", german, native="de")
    assert "in German" in german.prompts[0]
    default = FakeProvider()
    run("zzzz", default, native=None)
    assert "in English" in default.prompts[0]


@pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")
def test_guess_is_stored():
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        try:
            uid = uuid.uuid4()
            conn.execute(
                "insert into auth.users (id, email) values (%s, %s)", (uid, f"{uid}@example.com")
            )
            set_native_language(conn, uid, "de")
            idx = first_word_index()
            result = submit_sample_guess(conn, uid, "es", idx, " zzzz ", FakeProvider())
            [saved] = list_guesses(conn, uid, "es")
            assert saved.lemma == result.lemma
            assert saved.guess == "zzzz"
            assert saved.token_index == idx
            assert saved.verdict == Verdict.CLOSE
            assert saved.explanation == "Nearly."
        finally:
            conn.rollback()
