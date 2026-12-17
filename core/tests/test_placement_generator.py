import json

import pytest

from tutor_core.levels import Level
from tutor_core.placement_generator import (
    PlacementGenerationError,
    PlacementQuestion,
    PlacementText,
    build_prompt,
    generate_placement_text,
)


class FakeProvider:
    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []

    def complete(self, prompt):
        self.prompts.append(prompt)
        return self.replies.pop(0)


def choice(**over):
    q = {"kind": "choice", "question": "Q?", "options": ["a", "b", "c", "d"], "answer_index": 1}
    q.update(over)
    return q


def open_q(**over):
    q = {"kind": "open", "question": "Say something.", "model_answer": "Hola."}
    q.update(over)
    return q


def reply(questions=None, words=15, text=None):
    if questions is None:
        questions = [choice(), choice(), open_q()]
    body = text if text is not None else " ".join(["palabra"] * words)
    return json.dumps({"text": body, "questions": questions})


def test_good_reply_parses():
    provider = FakeProvider([reply()])
    result = generate_placement_text("Spanish", "English", Level.A1, provider)
    assert isinstance(result, PlacementText)
    assert result.level is Level.A1
    assert len(result.questions) == 3
    first = result.questions[0]
    assert isinstance(first, PlacementQuestion)
    assert first.kind == "choice"
    assert sorted(first.options) == ["a", "b", "c", "d"]
    assert first.options[first.answer_index] == "b"  # still the correct one after shuffling
    assert result.questions[2].kind == "open"
    assert result.questions[2].options == []
    assert result.questions[2].model_answer == "Hola."
    assert len(provider.prompts) == 1


def test_fenced_reply_parses():
    provider = FakeProvider(["```json\n" + reply() + "\n```"])
    assert generate_placement_text("Spanish", "English", Level.A1, provider).text


@pytest.mark.parametrize(
    "bad",
    [
        "not json",
        "[]",
        json.dumps({"questions": []}),
        reply(text="  "),
        reply(words=1),
        reply(words=500),
        reply(questions=[choice(), open_q()]),
        reply(questions=[choice(), choice(), choice()]),
        reply(questions=[open_q(), open_q(), open_q()]),
        reply(questions=[choice(options=["a", "b", "c"]), choice(), open_q()]),
        reply(questions=[choice(answer_index=4), choice(), open_q()]),
        reply(questions=[choice(answer_index=True), choice(), open_q()]),
        reply(questions=[choice(kind="essay"), choice(), open_q()]),
        reply(questions=[choice(), choice(), open_q(model_answer="")]),
        reply(questions=[choice(), choice(), open_q(options=["a"])]),
        reply(questions=[choice(question=""), choice(), open_q()]),
    ],
)
def test_broken_replies_raise(bad):
    provider = FakeProvider([bad, bad])
    with pytest.raises(PlacementGenerationError):
        generate_placement_text("Spanish", "English", Level.A1, provider)
    assert len(provider.prompts) == 2  # one retry, no more


def test_error_is_a_value_error():
    assert issubclass(PlacementGenerationError, ValueError)


def test_retry_recovers_and_includes_feedback():
    provider = FakeProvider(["nope", reply()])
    result = generate_placement_text("Spanish", "English", Level.A1, provider)
    assert result.text
    assert "rejected" in provider.prompts[1]
    assert "not valid JSON" in provider.prompts[1]


def test_length_grows_with_level():
    long_text = reply(words=150)
    with pytest.raises(PlacementGenerationError):
        generate_placement_text("Spanish", "English", Level.A0, FakeProvider([long_text] * 2))
    assert generate_placement_text("Spanish", "English", Level.B2, FakeProvider([long_text]))


def test_prompt_names_level_and_question_language():
    a1 = build_prompt("Spanish", "English", Level.A1)
    b1 = build_prompt("Spanish", "English", Level.B1)
    assert "CEFR level A1" in a1
    assert "CEFR level B1" in b1
    assert 'Every "question" and every choice option is in English.' in a1
    assert 'Every "question" and every choice option is in Spanish.' in b1
    assert "JSON" in a1


def test_parse_shuffles_with_seeded_rng():
    import random

    from tutor_core.placement_generator import parse_reply

    seen = set()
    rng = random.Random(0)
    for _ in range(100):
        parsed = parse_reply(reply(), Level.A1, rng)
        q = parsed.questions[0]
        assert q.options[q.answer_index] == "b"
        seen.add(q.answer_index)
    assert seen == {0, 1, 2, 3}
