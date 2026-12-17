import random

import pytest

from tutor_core.shuffle import shuffle_options


def test_correct_option_stays_correct():
    rng = random.Random(1)
    options = ["a", "b", "c", "d"]
    for _ in range(50):
        shuffled, index = shuffle_options(options, 1, rng)
        assert sorted(shuffled) == options
        assert shuffled[index] == "b"


def test_correct_option_lands_everywhere():
    rng = random.Random(0)
    seen = {shuffle_options(["a", "b", "c", "d"], 0, rng)[1] for _ in range(200)}
    assert seen == {0, 1, 2, 3}


def test_does_not_change_input():
    options = ["a", "b", "c"]
    shuffle_options(options, 0, random.Random(3))
    assert options == ["a", "b", "c"]


def test_bad_index_raises():
    with pytest.raises(ValueError):
        shuffle_options(["a", "b"], 2)
