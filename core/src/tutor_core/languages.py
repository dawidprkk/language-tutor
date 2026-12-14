"""Supported languages. Single source of truth for all clients."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    code: str
    name: str
    native_name: str


LANGUAGES: tuple[Language, ...] = (
    Language("en", "English", "English"),
    Language("de", "German", "Deutsch"),
    Language("es", "Spanish", "Español"),
    Language("pt-BR", "Portuguese (Brazil)", "Português (Brasil)"),
    Language("pl", "Polish", "Polski"),
)

_BY_CODE = {lang.code.lower(): lang for lang in LANGUAGES}


def find_language(code: str) -> Language | None:
    """Look up a language by code, case-insensitively. Unknown codes give None."""
    return _BY_CODE.get(code.lower())
