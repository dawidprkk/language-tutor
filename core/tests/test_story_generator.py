import json

import pytest

from tutor_core.coverage import MIN_KNOWN_LEMMAS
from tutor_core.levels import Level
from tutor_core.story_generator import (
    MAX_KNOWN_IN_PROMPT,
    GeneratedStory,
    QuizQuestion,
    StoryGenerationError,
    build_prompt,
    generate_story,
)
from tutor_core.story_plan import StoryWordPlan

FILLER = {f"filler{i}" for i in range(MIN_KNOWN_LEMMAS)}
KNOWN = frozenset(FILLER | {"casa"})


class FakeProvider:
    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []

    def complete(self, prompt):
        self.prompts.append(prompt)
        return self.replies.pop(0)


def plan(known=KNOWN, due=("perro",)):
    return StoryWordPlan(
        session_number=2,
        due_lemmas=list(due),
        rare_lemmas=["gato"],
        known_lemmas=frozenset(known),
    )


def reply(extra="perro", filler=25, names=(), questions=3, fenced=False):
    data = {
        "title": "Mi casa",
        "body": ("casa " * filler + extra).strip(),
        "names": list(names),
        "questions": [
            {"question": f"Pregunta {i}", "options": ["a", "b", "c"], "answer_index": i % 3}
            for i in range(questions)
        ],
    }
    text = json.dumps(data)
    return f"```json\n{text}\n```" if fenced else text


def test_success_first_try():
    provider = FakeProvider([reply(fenced=True)])
    story = generate_story(
        provider,
        "es",
        Level.A1,
        plan(due=["perro"]),
    )
    assert isinstance(story, GeneratedStory)
    assert story.coverage_ok
    assert story.title == "Mi casa"
    assert len(story.questions) == 3
    q = story.questions[1]
    assert isinstance(q, QuizQuestion)
    assert q.question == "Pregunta 1"
    assert sorted(q.options) == ["a", "b", "c"]
    assert q.options[q.answer_index] == "b"  # the correct option survives the shuffle
    assert len(provider.prompts) == 1
    assert "perro" in provider.prompts[0]
    assert "gato" in provider.prompts[0]


def test_retry_prompt_contains_feedback():
    # First story lacks the due word "perro" and adds two new words.
    provider = FakeProvider([reply(extra="luna sol"), reply(extra="perro")])
    story = generate_story(provider, "es", Level.A1, plan())
    assert story.coverage_ok
    assert len(provider.prompts) == 2
    assert "Include these words: 'perro'." in provider.prompts[1]
    assert "Too many new words" in provider.prompts[1]
    assert "Include these words" not in provider.prompts[0]


def test_names_are_allowed():
    provider = FakeProvider([reply(extra="perro Pedro Ana", names=["Pedro", "Ana"])])
    story = generate_story(provider, "es", Level.A1, plan())
    assert story.coverage_ok
    assert story.new_word_ratio == pytest.approx(1 / 28)


def test_invalid_json_then_valid():
    provider = FakeProvider(["not json at all", reply()])
    story = generate_story(provider, "es", Level.A1, plan())
    assert story.coverage_ok
    assert "not valid JSON" in provider.prompts[1]


def test_all_over_budget_returns_fewest_new_words():
    replies = [
        reply(extra="perro luna sol mar"),
        reply(extra="perro luna sol"),
        reply(extra="perro luna sol mar"),
    ]
    provider = FakeProvider(replies)
    story = generate_story(provider, "es", Level.A1, plan())
    assert not story.coverage_ok
    assert len(provider.prompts) == 3
    assert story.new_word_ratio == pytest.approx(3 / 28)


def test_all_unparseable_raises():
    provider = FakeProvider(["nope", "{}", "[]"])
    with pytest.raises(StoryGenerationError):
        generate_story(provider, "es", Level.A1, plan())
    assert len(provider.prompts) == 3


@pytest.mark.parametrize(
    "bad",
    [
        reply(filler=5),
        reply(filler=150),
        reply(questions=2),
        json.dumps({"title": "x", "body": "casa " * 25, "names": []}),
        json.dumps(
            {
                "title": "x",
                "body": "casa " * 25,
                "names": [],
                "questions": [{"question": "q", "options": ["a", "b"], "answer_index": 0}] * 3,
            }
        ),
        json.dumps(
            {
                "title": "x",
                "body": "casa " * 25,
                "names": [],
                "questions": [{"question": "q", "options": ["a", "b", "c"], "answer_index": 3}] * 3,
            }
        ),
    ],
)
def test_bad_replies_fail_the_attempt(bad):
    with pytest.raises(StoryGenerationError):
        generate_story(FakeProvider([bad]), "es", Level.A1, plan(), max_attempts=1)


def test_cold_start_prompt_has_no_new_word_limit():
    cold = FakeProvider([reply()])
    generate_story(cold, "es", Level.A1, plan(known={"casa"}))
    normal = FakeProvider([reply()])
    generate_story(normal, "es", Level.A1, plan())
    assert "at most" not in cold.prompts[0]
    assert "very common, simple words" in cold.prompts[0]
    assert "at most 1 new words" in normal.prompts[0]
    assert "very common, simple words" not in normal.prompts[0]


LETTERS = "abcdefghijklmnopqrstuvwxyz"


def _known_words(prompt):
    start = prompt.index("student already knows: ") + len("student already knows: ")
    return prompt[start : prompt.index(".\n", start)].split(", ")


def test_short_known_list_is_complete_and_not_marked_partial():
    prompt = build_prompt("es", Level.A1, plan())
    assert sorted(_known_words(prompt)) == sorted(KNOWN)
    assert "only part" not in prompt


def test_long_known_list_is_a_sample_over_the_whole_alphabet():
    known = {f"{a}{i:04d}" for a in LETTERS for i in range(100)} | {"zzdue", "zzrare"}
    p = StoryWordPlan(2, ["zzdue"], ["zzrare"], frozenset(known))
    prompt = build_prompt("es", Level.A1, p)
    words = _known_words(prompt)
    assert len(words) == MAX_KNOWN_IN_PROMPT
    assert words == sorted(words)
    assert {"zzdue", "zzrare"} <= set(words)
    assert set(LETTERS) <= {w[0] for w in words}
    assert "only part of the words the student knows" in prompt


def test_quiz_options_are_shuffled_and_answer_follows():
    import random

    from tutor_core.story_generator import parse_reply

    question = {"question": "q", "options": ["a", "b", "c"], "answer_index": 0}
    raw = json.dumps(
        {
            "title": "t",
            "body": " ".join(["palabra"] * 30),
            "names": [],
            "questions": [question] * 3,
        }
    )
    rng = random.Random(0)
    seen = set()
    for _ in range(100):
        for q in parse_reply(raw, rng).questions:
            assert q.options[q.answer_index] == "a"
            seen.add(q.answer_index)
    assert seen == {0, 1, 2}
