import asyncio

import pytest

from tutor_agent.main import end_after, read_brief
from tutor_core.levels import Level
from tutor_core.talks import make_brief


def test_local_session_defaults_to_english_a1(monkeypatch):
    monkeypatch.delenv("TUTOR_LANGUAGE", raising=False)
    monkeypatch.delenv("TUTOR_LEVEL", raising=False)
    assert read_brief("") == make_brief("en", "A1")


def test_local_session_reads_the_environment(monkeypatch):
    monkeypatch.setenv("TUTOR_LANGUAGE", "PT-br")
    monkeypatch.setenv("TUTOR_LEVEL", "b1")
    brief = read_brief("")
    assert (brief.language.code, brief.level) == ("pt-BR", Level.B1)


def test_the_brief_from_the_api_wins(monkeypatch):
    monkeypatch.setenv("TUTOR_LANGUAGE", "de")
    brief = make_brief("pl", "B2")
    assert read_brief(brief.to_json()) == brief


@pytest.mark.parametrize(("name", "value"), [("TUTOR_LANGUAGE", "xx"), ("TUTOR_LEVEL", "B3")])
def test_unknown_values_are_named_in_the_error(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=value):
        read_brief("")


class FakeSession:
    def __init__(self):
        self.calls = []

    async def interrupt(self, *, force):
        self.calls.append("interrupt")

    async def generate_reply(self, *, instructions, allow_interruptions):
        self.calls.append("goodbye")

    def shutdown(self):
        self.calls.append("shutdown")


def test_the_talk_ends_with_a_goodbye_when_the_time_is_up():
    session = FakeSession()
    asyncio.run(end_after(session, 0))
    assert session.calls == ["interrupt", "goodbye", "shutdown"]


def test_the_talk_ends_even_if_the_goodbye_hangs(monkeypatch):
    class HangingSession(FakeSession):
        async def generate_reply(self, **_kwargs):
            await asyncio.sleep(60)

    monkeypatch.setattr("tutor_agent.main.GOODBYE_SECONDS", 0.01)
    session = HangingSession()
    asyncio.run(end_after(session, 0))
    assert session.calls == ["interrupt", "shutdown"]
