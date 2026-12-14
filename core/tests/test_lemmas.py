import pytest

from tutor_core.lemmas import Token, lemmatize, unique_lemmas


def _lemma(text: str, language: str) -> str:
    return lemmatize(text, language)[0].lemma.lower()


@pytest.mark.parametrize("form", ["dom", "domu", "domem"])
def test_polish_forms_share_lemma(form):
    assert _lemma(form, "pl") == "dom"


def test_german():
    assert _lemma("Häuser", "de") == "haus"


def test_spanish():
    assert _lemma("casas", "es") == "casa"


def test_portuguese():
    assert _lemma("casas", "pt-BR") == "casa"


def test_english():
    assert _lemma("houses", "en") == "house"


def test_punctuation_and_numbers_are_not_words():
    tokens = lemmatize("I have 3 houses, yes!", "en")
    flags = {t.text: t.is_word for t in tokens}
    assert flags["3"] is False
    assert flags[","] is False
    assert flags["!"] is False
    assert flags["houses"] is True


def test_spaces_are_not_words():
    tokens = lemmatize("a  b", "en")
    assert [t.is_word for t in tokens if t.text.isspace()] == [False]


def test_token_is_frozen():
    token = lemmatize("house", "en")[0]
    assert isinstance(token, Token)
    with pytest.raises(AttributeError):
        token.lemma = "x"  # type: ignore[misc]


def test_unique_lemmas_order_and_duplicates():
    lemmas = unique_lemmas("I see houses, a house! 42 houses.", "en")
    assert lemmas.count("house") == 1
    assert lemmas.index("see") < lemmas.index("house")
    assert "42" not in lemmas and "," not in lemmas
    assert unique_lemmas("dom domu domem", "pl") == ["dom"]


def test_contraction_pieces_are_words():
    lemmas = unique_lemmas("I don't know, it's fine", "en")
    assert "not" in lemmas
    assert "be" in lemmas


def test_unknown_language_raises():
    with pytest.raises(ValueError):
        lemmatize("hello", "xx")
    with pytest.raises(ValueError):
        unique_lemmas("hello", "xx")
