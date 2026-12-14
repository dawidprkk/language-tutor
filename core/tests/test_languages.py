import dataclasses

import pytest

from tutor_core.languages import LANGUAGES, Language, find_language


def test_languages_list():
    assert [(x.code, x.name, x.native_name) for x in LANGUAGES] == [
        ("en", "English", "English"),
        ("de", "German", "Deutsch"),
        ("es", "Spanish", "Español"),
        ("pt-BR", "Portuguese (Brazil)", "Português (Brasil)"),
        ("pl", "Polish", "Polski"),
    ]


def test_find_language():
    assert find_language("de") == Language("de", "German", "Deutsch")


def test_find_language_case_insensitive():
    found = find_language("pt-br")
    assert found is not None
    assert found.code == "pt-BR"


def test_find_language_unknown():
    assert find_language("xx") is None


def test_language_is_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        LANGUAGES[0].code = "xx"  # type: ignore[misc]
