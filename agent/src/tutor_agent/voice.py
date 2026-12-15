"""Which voice and turn detection to use for each language."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class VoiceSetup:
    stt_language: str
    tts_voice: str
    # "model": LiveKit's turn detector, which listens to meaning and tone.
    # "vad": silence only, for languages the turn detector doesn't support.
    turn_detection: Literal["model", "vad"]


STT_MODEL = "deepgram/nova-3"
LLM_MODEL = "google/gemma-4-31b-it"
TTS_MODEL = "gradium/default"

_VOICES: dict[str, VoiceSetup] = {
    "en": VoiceSetup("en", "3ZFJotntJMBwFIHQ", "model"),
    "de": VoiceSetup("de", "vPz7kQwIwbhPZLcC", "model"),
    "es": VoiceSetup("es", "0ZeGeVkXIbNr2MSq", "model"),
    "pt-BR": VoiceSetup("pt-BR", "uCqxlQCKi8sPHwG2", "model"),
    "pl": VoiceSetup("pl", "GuuodYmfZqH61fGV", "vad"),
}


def voice_for(language_code: str) -> VoiceSetup:
    """Return the voice setup for a language code from `tutor_core.languages`."""
    try:
        return _VOICES[language_code]
    except KeyError:
        raise ValueError(f"no voice set up for language {language_code!r}") from None
