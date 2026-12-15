"""LiveKit voice agent: the tutor you can talk to about the story.

Run locally from the repo root:
    TUTOR_LANGUAGE=pl TUTOR_LEVEL=A1 uv run python -m tutor_agent.main console

For the "Start talking" button on the lesson page, let it wait for students:
    uv run python -m tutor_agent.main dev
Don't use `start` locally: it refuses talks when the computer is busy.
"""

import asyncio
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
    room_io,
)
from livekit.plugins import silero

from tutor_agent.latency import ReplyDelays
from tutor_agent.prompts import build_system_prompt
from tutor_agent.voice import LLM_MODEL, STT_MODEL, TTS_MODEL, voice_for
from tutor_core.languages import Language
from tutor_core.talks import (
    TALK_AGENT_NAME,
    TALK_LIMIT_SECONDS,
    TalkBrief,
    make_brief,
    parse_brief,
)

# The talk ends after this even if the goodbye fails or hangs.
GOODBYE_SECONDS = 15

logger = logging.getLogger("tutor_agent")

# One tutor process waits ready, so it joins in about a second. Without it, `dev` mode
# starts the process when the student calls. A busy laptop can need over 10 s for that.
server = AgentServer(num_idle_processes=1, initialize_process_timeout=30)


def read_brief(metadata: str) -> TalkBrief:
    """The API sends the brief with the job. A local session reads the environment."""
    if metadata:
        return parse_brief(metadata)
    return make_brief(
        os.environ.get("TUTOR_LANGUAGE", "en"),
        os.environ.get("TUTOR_LEVEL", "A1"),
    )


async def end_after(session: AgentSession, seconds: float) -> None:
    """End the talk when its time is up. The tutor says goodbye first."""
    await asyncio.sleep(seconds)
    try:
        async with asyncio.timeout(GOODBYE_SECONDS):
            await session.interrupt(force=True)
            await session.generate_reply(
                instructions="The time is up. Say goodbye in one short sentence. Ask nothing.",
                allow_interruptions=False,
            )
    except Exception:
        logger.exception("no goodbye, ending the talk anyway")
    session.shutdown()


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


@server.rtc_session(agent_name=TALK_AGENT_NAME)
async def tutor_session(ctx: JobContext) -> None:
    brief = read_brief(ctx.job.metadata)
    session = build_session(brief.language)
    delays = ReplyDelays()

    @session.on("conversation_item_added")
    def on_item(event: ConversationItemAddedEvent) -> None:
        if getattr(event.item, "role", None) == "assistant":
            delays.add(event.item.metrics.get("e2e_latency"))
            logger.info(delays.summary())

    prompt = build_system_prompt(brief.language.name, brief.level, brief.story)
    await session.start(
        room=ctx.room,
        agent=Agent(instructions=prompt),
        # Closing the room also disconnects the student, so nothing keeps running.
        room_options=room_io.RoomOptions(delete_room_on_close=True),
    )
    timer = asyncio.create_task(end_after(session, TALK_LIMIT_SECONDS))
    session.on("close", lambda _event: timer.cancel())
    await session.generate_reply(
        instructions="Greet the student and ask one easy question about the story."
    )


if __name__ == "__main__":
    load_dotenv()
    cli.run_app(server)
