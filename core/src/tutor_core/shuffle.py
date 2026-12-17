"""Shuffle the options of a multiple-choice question.

LLMs put the correct option at the same few positions almost every time.
"""

import random


def shuffle_options(
    options: list[str], answer_index: int, rng: random.Random | None = None
) -> tuple[list[str], int]:
    """Return the options in random order and the new index of the correct one."""
    if not 0 <= answer_index < len(options):
        raise ValueError("answer_index is out of range")
    order = list(range(len(options)))
    (rng or random).shuffle(order)
    return [options[i] for i in order], order.index(answer_index)
