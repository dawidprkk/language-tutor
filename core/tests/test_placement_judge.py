import pytest

from tutor_core.placement_generator import PlacementQuestion
from tutor_core.placement_judge import (
    MAX_ANSWER_CHARS,
    PlacementJudgeError,
    PlacementVerdict,
    judge_placement_answer,
)


class FakeProvider:
    def __init__(self, reply="VERDICT: correct\nREASON: Fine."):
        self.reply = reply
        self.prompts = []

    def complete(self, prompt):
        self.prompts.append(prompt)
        return self.reply


LANG = "Spanish"
CHOICE = PlacementQuestion("choice", "Q?", ["a", "b", "c", "d"], answer_index=2)
OPEN = PlacementQuestion("open", "Say hi.", [], model_answer="Hola, amigo.")


def test_right_choice():
    p = FakeProvider()
    assert judge_placement_answer(CHOICE, "t", 2, LANG, p).correct is True
    assert p.prompts == []


def test_wrong_choice():
    p = FakeProvider()
    assert judge_placement_answer(CHOICE, "t", 0, LANG, p).correct is False
    assert p.prompts == []


@pytest.mark.parametrize("bad", [-1, 4, 99])
def test_bad_index_raises(bad):
    with pytest.raises(ValueError):
        judge_placement_answer(CHOICE, "t", bad, LANG, FakeProvider())


@pytest.mark.parametrize("question", [CHOICE, OPEN])
def test_dont_know_is_wrong_without_call(question):
    p = FakeProvider()
    verdict = judge_placement_answer(question, "t", None, LANG, p)
    assert verdict.correct is False
    assert p.prompts == []


@pytest.mark.parametrize("empty", ["", "   ", "\n\t"])
def test_empty_open_answer_is_wrong_without_call(empty):
    p = FakeProvider()
    assert judge_placement_answer(OPEN, "t", empty, LANG, p).correct is False
    assert p.prompts == []


def test_too_long_raises_before_call():
    p = FakeProvider()
    with pytest.raises(ValueError):
        judge_placement_answer(OPEN, "t", "x" * (MAX_ANSWER_CHARS + 1), LANG, p)
    assert p.prompts == []


def test_answer_at_limit_is_allowed():
    p = FakeProvider()
    judge_placement_answer(OPEN, "t", "x" * MAX_ANSWER_CHARS, LANG, p)
    assert len(p.prompts) == 1


def test_exact_open_match_without_call():
    p = FakeProvider()
    verdict = judge_placement_answer(OPEN, "t", "  hola AMIGO! ", LANG, p)
    assert verdict.correct is True
    assert p.prompts == []


def test_llm_correct():
    p = FakeProvider("VERDICT: correct\nREASON: Same meaning.")
    verdict = judge_placement_answer(OPEN, "the text", "Buenas, amigo", LANG, p)
    assert verdict == PlacementVerdict(True, "Same meaning.")
    assert len(p.prompts) == 1
    for part in ("the text", "Say hi.", "Hola, amigo.", "Buenas, amigo"):
        assert part in p.prompts[0]


def test_prompt_names_the_language():
    p = FakeProvider()
    judge_placement_answer(OPEN, "t", "Buenas, amigo", "Spanish", p)
    prompt = p.prompts[0]
    assert "written in Spanish" in prompt
    assert "any other language is wrong" in prompt


def test_prompt_accepts_small_grammar_mistakes():
    p = FakeProvider()
    judge_placement_answer(OPEN, "t", "Ela gosta ir a praia", "Portuguese", p)
    prompt = p.prompts[0]
    assert "Small grammar mistakes are fine" in prompt
    assert "missing article or" in prompt and "preposition" in prompt
    assert "wrong ending" in prompt
    assert "when the meaning is clear" in prompt
    assert "small spelling mistakes" in prompt
    assert "written in Portuguese" in prompt
    assert "wrong, meaningless or off-topic answer is wrong" in prompt


def test_llm_wrong():
    p = FakeProvider("VERDICT: wrong\nREASON: Off topic.")
    verdict = judge_placement_answer(OPEN, "t", "banana", LANG, p)
    assert verdict == PlacementVerdict(False, "Off topic.")


@pytest.mark.parametrize(
    "bad",
    ["", "nonsense", "VERDICT: maybe\nREASON: x", "VERDICT: correct", "REASON: only"],
)
def test_broken_reply_raises(bad):
    with pytest.raises(PlacementJudgeError):
        judge_placement_answer(OPEN, "t", "banana", LANG, FakeProvider(bad))


def test_error_is_a_value_error():
    assert issubclass(PlacementJudgeError, ValueError)
