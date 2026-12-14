import pytest

from tutor_core.levels import Level, is_beginner, parse_level


def test_level_order():
    assert [level.value for level in Level] == ["A0", "A1", "A2", "B1", "B2", "C1"]


@pytest.mark.parametrize(
    ("level", "expected"),
    [
        (Level.A0, True),
        (Level.A1, True),
        (Level.A2, True),
        (Level.B1, False),
        (Level.B2, False),
        (Level.C1, False),
    ],
)
def test_is_beginner(level, expected):
    assert is_beginner(level) is expected


@pytest.mark.parametrize("text", ["b1", "B1", " b1 "])
def test_parse_level_is_case_insensitive(text):
    assert parse_level(text) is Level.B1


@pytest.mark.parametrize("text", ["", "C2", "beginner"])
def test_parse_level_rejects_unknown(text):
    with pytest.raises(ValueError):
        parse_level(text)
