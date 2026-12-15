"""LiveKit voice agent: the tutor you can talk to.

Run locally from the repo root:
    TUTOR_LANGUAGE=pl TUTOR_LEVEL=A1 uv run python -m tutor_agent.main console
"""

import logging
import os

from dotenv import load_dotenv
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    ConversationItemAddedEvent,
    JobContext,
    TurnHandlingOptions,
    cli,
    inference,
)
from livekit.plugins import silero

from tutor_agent.latency import ReplyDelays
from tutor_agent.prompts import build_system_prompt
from tutor_agent.voice import LLM_MODEL, STT_MODEL, TTS_MODEL, voice_for
from tutor_core.languages import Language, find_language
from tutor_core.levels import Level

AGENT_NAME = "tutor"

logger = logging.getLogger("tutor_agent")

server = AgentServer()


def settings_from_env() -> tuple[Language, Level]:
    """Language and level for a local session. The lesson page will send them later."""
    code = os.environ.get("TUTOR_LANGUAGE", "en")
    language = find_language(code)
    if language is None:
        raise ValueError(f"unknown TUTOR_LANGUAGE {code!r}")
    return language, Level(os.environ.get("TUTOR_LEVEL", "A1").upper())


def build_session(language: Language) -> AgentSession:
    """Connect the three models: speech to text, LLM, text to speech."""
    setup = voice_for(language.code)
    return AgentSession(
        stt=inference.STT(STT_MODEL, language=setup.stt_language),
        llm=inference.LLM(LLM_MODEL),
        tts=inference.TTS(TTS_MODEL, voice=setup.tts_voice, language=setup.stt_language),
        vad=silero.VAD.load(),
        turn_handling=TurnHandlingOptions(
            turn_detection=inference.TurnDetector() if setup.turn_detection == "model" else "vad",
        ),
    )


@server.rtc_session(agent_name=AGENT_NAME)
async def tutor_session(ctx: JobContext) -> None:
    language, level = settings_from_env()
    session = build_session(language)
    delays = ReplyDelays()

    @session.on("conversation_item_added")
    def on_item(event: ConversationItemAddedEvent) -> None:
        if getattr(event.item, "role", None) == "assistant":
            delays.add(event.item.metrics.get("e2e_latency"))
            logger.info(delays.summary())

    await session.start(
        room=ctx.room, agent=Agent(instructions=build_system_prompt(language.name, level))
    )
    await session.generate_reply(instructions="Greet the student and ask one easy question.")


if __name__ == "__main__":
    load_dotenv()
    cli.run_app(server)
