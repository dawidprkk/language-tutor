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


@pytest.mark.parametrize(
    ("text", "lemma"),
    [
        ("ao", "ao"),
        ("às", "ao"),
        ("à", "ao"),
        ("do", "do"),
        ("da", "do"),
        ("no", "no"),
        ("na", "no"),
        ("nas", "no"),
        ("pela", "pelo"),
        ("pelos", "pelo"),
        ("dele", "dele"),
        ("dela", "dele"),
        ("nesse", "nesse"),
        ("naquele", "naquele"),
        ("num", "num"),
        ("deste", "deste"),
        ("desse", "desse"),
        ("daquele", "daquele"),
        ("neste", "neste"),
    ],
)
def test_portuguese_contractions_have_one_word_lemma(text, lemma):
    assert _lemma(text, "pt-BR") == lemma


def test_portuguese_pronoun_nos_is_not_a_contraction():
    lemma = next(t.lemma for t in lemmatize("Ele nos viu", "pt-BR") if t.text == "nos")
    assert lemma != "no"
    assert " " not in lemma


def test_multi_word_lemma_falls_back_to_lowercase_text(monkeypatch):
    from tutor_core import lemmas

    monkeypatch.setattr(lemmas, "_PT_CONTRACTIONS", {})
    token = lemmatize("Ao", "pt-BR")[0]
    assert " " not in token.lemma
    assert lemmas._lemma("Foo", "a b", "en") == "foo"


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("Vou ao mercado e falo às amigas pela rua, num dia nesse lugar.", "pt-BR"),
        ("I don't know, it's fine", "en"),
        ("Ich gehe zum Haus", "de"),
        ("Voy al mercado", "es"),
        ("Idę do domu", "pl"),
    ],
)
def test_no_word_lemma_has_space(text, language):
    assert not [t.lemma for t in lemmatize(text, language) if t.is_word and " " in t.lemma]


def test_unknown_language_raises():
    with pytest.raises(ValueError):
        lemmatize("hello", "xx")
    with pytest.raises(ValueError):
        unique_lemmas("hello", "xx")
