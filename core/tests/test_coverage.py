import pytest

from tutor_core.coverage import MIN_KNOWN_LEMMAS, check_coverage, new_word_budget
from tutor_core.levels import Level

FILLER = {f"filler{i}" for i in range(MIN_KNOWN_LEMMAS)}
ES_KNOWN = FILLER | {"yo", "vivir", "en", "un", "casa", "grande", "y", "bonito"}


@pytest.mark.parametrize(
    ("level", "words", "expected"),
    [
        (Level.A0, 100, 3),
        (Level.A1, 100, 3),
        (Level.A2, 100, 3),
        (Level.B1, 100, 5),
        (Level.B2, 100, 5),
        (Level.C1, 100, 10),
        (Level.A0, 10, 1),
        (Level.C1, 0, 1),
    ],
)
def test_budget(level, words, expected):
    assert new_word_budget(level, words) == expected


def test_within_budget():
    # 100 words, 3 new lemmas allowed at A1.
    text = "casa " * 97 + "perro gato pez"
    report = check_coverage(text, "es", Level.A1, ES_KNOWN, [])
    assert report.word_count == 100
    assert report.new_lemmas == ["perro", "gato", "pez"]
    assert report.new_ratio == pytest.approx(0.03)
    assert report.budget == 3
    assert report.ok
    assert report.feedback() == ""


def test_over_budget_feedback():
    text = "casa " * 96 + "cotidiano amanecer perro gato"
    report = check_coverage(text, "es", Level.A1, ES_KNOWN, [])
    assert not report.ok
    assert report.new_lemmas == ["cotidiano", "amanecer", "perro", "gato"]
    feedback = report.feedback()
    assert feedback.startswith("Too many new words: replace 'cotidiano'")
    assert "'gato'" in feedback


def test_missing_due():
    report = check_coverage(
        "Yo vivo en una casa grande.", "es", Level.A1, ES_KNOWN, ["casa", "perro"]
    )
    assert report.missing_due == ["perro"]
    assert not report.ok
    assert report.feedback() == "Include these words: 'perro'."


def test_both_problems_in_feedback():
    text = "casa " * 8 + "cotidiano amanecer"
    report = check_coverage(text, "es", Level.A1, ES_KNOWN, ["perro"])
    assert "Too many new words" in report.feedback()
    assert "Include these words: 'perro'." in report.feedback()


def test_inflected_forms_count_as_lemma():
    # "casas" and "casa" are one lemma; "Häuser" and "Haus" too.
    es = check_coverage("casas casa", "es", Level.C1, ES_KNOWN, ["casa"])
    assert es.new_lemmas == []
    assert es.ok
    de = check_coverage("Häuser Haus", "de", Level.C1, FILLER, [])
    assert de.new_lemmas == ["haus"]
    pl = check_coverage("dom domu domem", "pl", Level.C1, FILLER, [])
    assert pl.new_lemmas == ["dom"]


def test_punctuation_not_counted():
    report = check_coverage("casa, casa! casa.", "es", Level.A1, ES_KNOWN, [])
    assert report.word_count == 3


def test_allowed_lemmas_and_case_insensitive():
    text = "Casa " * 99 + "Maria"
    report = check_coverage(text, "es", Level.A0, {k.upper() for k in ES_KNOWN}, [], ["MARIA"])
    assert report.new_lemmas == []


def test_cold_start_skips_new_word_limit():
    report = check_coverage("perro gato pez casa", "es", Level.A0, {"casa"}, [])
    assert report.new_ratio > 0.5
    assert report.ok
    assert report.feedback() == ""


def test_cold_start_still_requires_due_words():
    report = check_coverage("perro gato", "es", Level.A0, set(), ["casa"])
    assert not report.ok
    assert report.feedback() == "Include these words: 'casa'."


def test_empty_text():
    report = check_coverage("", "es", Level.A1, ES_KNOWN, [])
    assert report.word_count == 0
    assert report.new_ratio == 0.0
    assert report.ok
