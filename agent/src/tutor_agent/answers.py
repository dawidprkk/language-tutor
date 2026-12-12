"""Compare a student's answer with the expected answer."""

import unicodedata


def normalize_answer(text: str) -> str:
    """Lowercase, drop punctuation and collapse spaces. Accents are kept."""
    # NFC makes "é" the same whether it was typed as one character or two.
    text = unicodedata.normalize("NFC", text).casefold()
    text = "".join(ch for ch in text if not unicodedata.category(ch).startswith("P"))
    return " ".join(text.split())


def answers_match(given: str, expected: str) -> bool:
    """Return True if both answers are the same after normalization."""
    return normalize_answer(given) == normalize_answer(expected)
