from tutor_core.levels import Level
from tutor_core.placement import (
    Answer,
    is_finished,
    next_level,
    placement_result,
)


def parse(text: str) -> list[Answer]:
    """'A0+ A1-' -> answers."""
    return [Answer(Level(t[:-1]), t[-1] == "+") for t in text.split()]


def test_empty_starts_at_a0():
    assert next_level([]) == Level.A0
    assert not is_finished([])
    assert placement_result([]) == Level.A0


def test_correct_moves_up():
    assert next_level(parse("A0+")) == Level.A1
    assert next_level(parse("A0+ A1+")) == Level.A2


def test_wrong_stays():
    assert next_level(parse("A0+ A1-")) == Level.A1


def test_stops_after_three_wrong_in_a_row():
    answers = parse("A0+ A1- A1+ A2- A2- A2-")
    assert next_level(answers) is None
    assert placement_result(answers) == Level.A1


def test_two_wrong_in_a_row_continues():
    assert next_level(parse("A0+ A1- A1-")) == Level.A1


def test_stops_when_more_than_half_wrong_at_a_level():
    answers = parse("A0+ A1- A1- A1+")
    assert next_level(answers) is None
    assert placement_result(answers) == Level.A0


def test_half_wrong_does_not_stop_and_needs_min_answers():
    assert next_level(parse("A0+ A1- A1+ A2+")) == Level.B1
    # 2 of 2 wrong at a level is not enough answers to stop
    assert next_level(parse("A0- A0-")) == Level.A0


def test_stops_on_correct_c1():
    answers = parse("A0+ A1+ A2+ B1+ B2+ C1+")
    assert next_level(answers) is None
    assert placement_result(answers) == Level.C1


def test_wrong_c1_continues():
    assert next_level(parse("A0+ A1+ A2+ B1+ B2+ C1-")) == Level.C1


def test_one_wrong_one_right_every_level_gives_c1():
    answers = parse("A0- A0+ A1- A1+ A2- A2+ B1- B1+ B2- B2+ C1- C1+")
    assert next_level(answers) is None
    assert placement_result(answers) == Level.C1


def test_result_is_a0_when_nothing_correct():
    assert placement_result(parse("A0- A0- A0-")) == Level.A0
