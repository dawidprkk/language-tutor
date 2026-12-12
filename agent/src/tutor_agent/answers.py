"""Compare a student's answer with the expected answer."""

import unicodedata


def normalize_answer(text: str) -> str:
    """Lowercase, drop punctuation and collapse spaces. Accents are kept."""
    # NFC makes "é" the same whether it was typed as one character or two.
    text = unicodedata.normalize("NFC", text).casefold()
    # Dashes (category Pd) become spaces so "fin-de-semana" keeps its word breaks.
    # All other punctuation is dropped, so "don't" becomes "dont".
    chars = []
    for ch in text:
        category = unicodedata.category(ch)
        if category == "Pd":
            chars.append(" ")
        elif not category.startswith("P"):
            chars.append(ch)
    text = "".join(chars)
    return " ".join(text.split())


def answers_match(given: str, expected: str) -> bool:
    """Return True if both answers are the same after normalization."""
    return normalize_answer(given) == normalize_answer(expected)
