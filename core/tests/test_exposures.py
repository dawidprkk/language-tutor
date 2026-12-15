import pytest

from tutor_core.exposures import (
    LEARNED_THRESHOLD,
    ExposureType,
    exposure_weight,
)


def test_values_match_database():
    assert {t.value for t in ExposureType} == {
        "seen",
        "heard",
        "guessed",
        "quiz",
        "produced",
    }


@pytest.mark.parametrize(
    ("type_", "expected"),
    [
        (ExposureType.SEEN, 1.0),
        (ExposureType.HEARD, 1.0),
        (ExposureType.GUESSED, 2.0),
        (ExposureType.QUIZ, 2.0),
        (ExposureType.PRODUCED, 3.0),
    ],
)
def test_weights(type_, expected):
    assert exposure_weight(type_) == expected


def test_guess_bonus():
    assert exposure_weight(ExposureType.GUESSED, correct=True) == 3.0
    assert exposure_weight(ExposureType.GUESSED, correct=False) == 2.0
    assert exposure_weight(ExposureType.GUESSED, correct=None) == 2.0


def test_guess_bonus_with_plain_string():
    assert exposure_weight("guessed", correct=True) == 3.0
    assert exposure_weight("guessed") == 2.0


def test_correct_ignored_for_other_types():
    assert exposure_weight(ExposureType.QUIZ, correct=True) == 2.0


def test_producing_outweighs_seeing():
    assert exposure_weight(ExposureType.PRODUCED) > exposure_weight(ExposureType.SEEN)


def test_threshold():
    assert LEARNED_THRESHOLD == 15.0
