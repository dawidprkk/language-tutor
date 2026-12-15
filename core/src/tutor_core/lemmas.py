"""Lemmatizer: turn text into tokens with dictionary forms (lemmas)."""

from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING

import spacy

if TYPE_CHECKING:
    from spacy.language import Language

_MODELS = {
    "en": "en_core_web_sm",
    "de": "de_core_news_sm",
    "es": "es_core_news_sm",
    "pt-BR": "pt_core_news_sm",
    "pl": "pl_core_news_sm",
}

# spaCy gives pt-BR contractions a two-word lemma ("a o"). Map the surface form
# to the masculine singular contraction instead.
_PT_CONTRACTIONS = {
    **dict.fromkeys(["ao", "à", "aos", "às"], "ao"),
    **dict.fromkeys(["do", "da", "dos", "das"], "do"),
    **dict.fromkeys(["no", "na", "nos", "nas"], "no"),
    **dict.fromkeys(["pelo", "pela", "pelos", "pelas"], "pelo"),
    **dict.fromkeys(["dele", "dela", "deles", "delas"], "dele"),
    **dict.fromkeys(["deste", "desta", "destes", "destas"], "deste"),
    **dict.fromkeys(["desse", "dessa", "desses", "dessas"], "desse"),
    **dict.fromkeys(["daquele", "daquela", "daqueles", "daquelas"], "daquele"),
    **dict.fromkeys(["neste", "nesta", "nestes", "nestas"], "neste"),
    **dict.fromkeys(["nesse", "nessa", "nesses", "nessas"], "nesse"),
    **dict.fromkeys(["naquele", "naquela", "naqueles", "naquelas"], "naquele"),
    **dict.fromkeys(["num", "numa", "nuns", "numas"], "num"),
    **dict.fromkeys(["dum", "duma", "duns", "dumas"], "dum"),
}


@dataclass(frozen=True)
class Token:
    text: str
    lemma: str
    pos: str
    is_word: bool
    whitespace: str = ""


@cache
def _load(language: str) -> "Language":
    return spacy.load(_MODELS[language])


def _nlp(language: str) -> "Language":
    if language not in _MODELS:
        raise ValueError(f"Unknown language code: {language!r}")
    return _load(language)


def _lemma(text: str, lemma: str, language: str) -> str:
    """One-word lemma: map pt-BR contractions, else fall back to the lowercase text.

    Only lemmas with a space are touched, so non-contractions ("nos" = us) keep spaCy's lemma.
    """
    if " " not in lemma.strip():
        return lemma
    if language == "pt-BR":
        mapped = _PT_CONTRACTIONS.get(text.lower())
        if mapped:
            return mapped
    return text.lower()


def lemmatize(text: str, language: str) -> list[Token]:
    """Split text into tokens with lemmas. Unknown language codes raise ValueError."""
    doc = _nlp(language)(text)
    return [
        Token(
            text=t.text,
            lemma=_lemma(t.text, t.lemma_, language),
            pos=t.pos_,
            is_word=any(c.isalpha() for c in t.text),
            whitespace=t.whitespace_,
        )
        for t in doc
    ]


def unique_lemmas(text: str, language: str) -> list[str]:
    """Lowercase lemmas of words only, in first-seen order, without duplicates."""
    seen: dict[str, None] = {}
    for token in lemmatize(text, language):
        if token.is_word:
            seen.setdefault(token.lemma.lower())
    return list(seen)
