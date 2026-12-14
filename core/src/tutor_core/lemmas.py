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


def lemmatize(text: str, language: str) -> list[Token]:
    """Split text into tokens with lemmas. Unknown language codes raise ValueError."""
    doc = _nlp(language)(text)
    return [
        Token(
            text=t.text,
            lemma=t.lemma_,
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
