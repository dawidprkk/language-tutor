import pytest

from tutor_agent.voice import voice_for
from tutor_core.languages import LANGUAGES


@pytest.mark.parametrize("code", [lang.code for lang in LANGUAGES])
def test_every_supported_language_has_a_voice(code):
    assert voice_for(code).tts_voice


def test_polish_uses_silence_because_the_turn_detector_does_not_support_it():
    assert voice_for("pl").turn_detection == "vad"
    assert voice_for("de").turn_detection == "model"


def test_unknown_language_is_an_error():
    with pytest.raises(ValueError, match="xx"):
        voice_for("xx")
