"""Coverage check: does a story have an acceptable share of new words?"""

import math
from collections.abc import Collection, Iterable
from dataclasses import dataclass

from tutor_core.lemmas import lemmatize
from tutor_core.levels import Level

# Maximum share of new (distinct) lemmas per word of text, by level.
NEW_WORD_SHARE_A = 0.03  # A0-A2
NEW_WORD_SHARE_B = 0.05  # B1-B2
NEW_WORD_SHARE_C = 0.10  # C1

NEW_WORD_SHARE: dict[Level, float] = {
    Level.A0: NEW_WORD_SHARE_A,
    Level.A1: NEW_WORD_SHARE_A,
    Level.A2: NEW_WORD_SHARE_A,
    Level.B1: NEW_WORD_SHARE_B,
    Level.B2: NEW_WORD_SHARE_B,
    Level.C1: NEW_WORD_SHARE_C,
}

# Below this many known lemmas the student is a cold start: the new-word limit is skipped.
MIN_KNOWN_LEMMAS = 100


def new_word_budget(level: Level, word_count: int) -> int:
    """How many new words a text of `word_count` words may contain (at least 1)."""
    return max(1, math.floor(NEW_WORD_SHARE[level] * word_count))


def _quoted(words: list[str]) -> str:
    quoted = [f"'{w}'" for w in words]
    if len(quoted) <= 1:
        return "".join(quoted)
    return ", ".join(quoted[:-1]) + " and " + quoted[-1]


@dataclass(frozen=True)
class CoverageReport:
    word_count: int
    new_lemmas: list[str]
    new_ratio: float
    budget: int
    missing_due: list[str]
    enforce_new_limit: bool = True

    @property
    def too_many_new(self) -> bool:
        return self.enforce_new_limit and len(self.new_lemmas) > self.budget

    @property
    def ok(self) -> bool:
        return not self.too_many_new and not self.missing_due

    def feedback(self) -> str:
        """One short English sentence telling the LLM what to fix. Empty when `ok`."""
        parts = []
        if self.too_many_new:
            parts.append(f"Too many new words: replace {_quoted(self.new_lemmas)}.")
        if self.missing_due:
            parts.append(f"Include these words: {_quoted(self.missing_due)}.")
        return " ".join(parts)


def check_coverage(
    text: str,
    language: str,
    level: Level,
    known_lemmas: Collection[str],
    due_lemmas: Iterable[str],
    allowed_lemmas: Iterable[str] = (),
) -> CoverageReport:
    """Check a story against the student's vocabulary.

    A lemma is new if it is in neither `known_lemmas` nor `allowed_lemmas`
    (case-insensitive). The report fails when there are more distinct new lemmas
    than `new_word_budget(level, word_count)`, or when a due lemma is missing.

    Cold start: when `known_lemmas` has fewer than `MIN_KNOWN_LEMMAS` entries, the
    new-word limit is not enforced; only missing due words make the report fail.
    """
    known = {w.lower() for w in known_lemmas}
    allowed = {w.lower() for w in allowed_lemmas}
    word_lemmas = [t.lemma.lower() for t in lemmatize(text, language) if t.is_word]
    in_text = set(word_lemmas)

    new: dict[str, None] = {}
    for lemma in word_lemmas:
        if lemma not in known and lemma not in allowed:
            new.setdefault(lemma)

    word_count = len(word_lemmas)
    missing: dict[str, None] = {}
    for due in due_lemmas:
        if due.lower() not in in_text:
            missing.setdefault(due.lower())

    return CoverageReport(
        word_count=word_count,
        new_lemmas=list(new),
        new_ratio=len(new) / word_count if word_count else 0.0,
        budget=new_word_budget(level, word_count),
        missing_due=list(missing),
        enforce_new_limit=len(known) >= MIN_KNOWN_LEMMAS,
    )
