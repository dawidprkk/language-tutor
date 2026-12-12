from tutor_agent.answers import answers_match, normalize_answer


def test_lowercases() -> None:
    assert normalize_answer("HoLa") == "hola"


def test_trims_spaces() -> None:
    assert normalize_answer("  hola  ") == "hola"


def test_collapses_repeated_spaces() -> None:
    assert normalize_answer("buenos    días\t amigo") == "buenos días amigo"


def test_removes_punctuation() -> None:
    assert normalize_answer("Hola, ¿cómo estás?") == "hola cómo estás"


def test_removes_spanish_marks() -> None:
    assert normalize_answer("¡Hola!") == "hola"
    assert normalize_answer("¿Qué?") == "qué"


def test_dashes_become_spaces() -> None:
    assert normalize_answer("fin-de-semana") == "fin de semana"
    assert normalize_answer("hola—adiós") == "hola adiós"
    assert answers_match("fin-de-semana", "fin de semana")


def test_apostrophes_are_removed() -> None:
    assert normalize_answer("don't") == "dont"


def test_keeps_accents() -> None:
    assert normalize_answer("está") == "está"


def test_empty_and_punctuation_only() -> None:
    assert normalize_answer("") == ""
    assert normalize_answer(" ¡¿!? ") == ""


def test_match_ignores_small_differences() -> None:
    assert answers_match("¡Hola!", "hola")
    assert answers_match("  Buenos   DÍAS. ", "buenos días")


def test_accents_change_meaning() -> None:
    assert not answers_match("esta", "está")
    assert not answers_match("está", "esta")


def test_composed_and_decomposed_accents_match() -> None:
    assert answers_match("está", "está")


def test_different_answers_do_not_match() -> None:
    assert not answers_match("hola", "adiós")
