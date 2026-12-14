import pytest

from tutor_core.judge import JudgeError, Judgement, Verdict, judge_guess


class FakeProvider:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.reply


def judge(provider: FakeProvider, guess: str = "dog") -> Judgement:
    return judge_guess("perro", "El perro corre.", guess, "Dog", "English", provider)


def test_exact_match_skips_provider() -> None:
    provider = FakeProvider("")
    result = judge(provider, " DOG! ")
    assert result.verdict == Verdict.RIGHT
    assert provider.prompts == []


@pytest.mark.parametrize("verdict", ["right", "close", "wrong"])
def test_parses_verdicts(verdict: str) -> None:
    provider = FakeProvider(f"VERDICT: {verdict}\nEXPLANATION: Because.")
    result = judge(provider, "puppy")
    assert result.verdict == Verdict(verdict)
    assert result.explanation == "Because."
    assert "perro" in provider.prompts[0]
    assert "puppy" in provider.prompts[0]


@pytest.mark.parametrize(
    "reply",
    ["", "hello", "VERDICT: maybe\nEXPLANATION: x", "VERDICT: close", "EXPLANATION: x"],
)
def test_bad_reply_raises(reply: str) -> None:
    with pytest.raises(JudgeError):
        judge(FakeProvider(reply), "puppy")
