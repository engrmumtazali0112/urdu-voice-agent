"""The voice pipeline: phone audio in, Urdu speech out."""

from __future__ import annotations

import os

from loguru import logger
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.frames.frames import LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.serializers.telnyx import TelnyxFrameSerializer
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.soniox.stt import SonioxSTTService
from pipecat.services.soniox.tts import SonioxTTSService
from pipecat.transcriptions.language import Language
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport

from .booking import AppointmentBook
from .captions import Captions, Translator
from .prompt import GREETING, system_prompt
from .tools import TOOLS, register_tools

# One shared book so callers see each other's bookings while the server runs.
BOOK = AppointmentBook()


def build_services():
    stt = SonioxSTTService(
        api_key=os.environ["SONIOX_API_KEY"],
        settings=SonioxSTTService.Settings(language_hints=[Language.UR, Language.EN]),
    )
    tts_settings = {"language": Language.UR}
    if os.getenv("SONIOX_VOICE"):
        tts_settings["voice"] = os.environ["SONIOX_VOICE"]
    tts = SonioxTTSService(
        api_key=os.environ["SONIOX_API_KEY"],
        settings=SonioxTTSService.Settings(**tts_settings),
    )
    llm = OpenAILLMService(
        api_key=os.environ["OPENAI_API_KEY"],
        settings=OpenAILLMService.Settings(model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"), temperature=0.4),
    )
    return stt, tts, llm


async def run_bot(websocket, call_data: dict) -> None:
    """Phone calls: Telnyx streams 8 kHz audio over a WebSocket."""
    caller = call_data.get("from") or "unknown"
    logger.info(f"Call {call_data['call_id']} from {caller}")

    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            add_wav_header=False,
            serializer=TelnyxFrameSerializer(
                stream_id=call_data["stream_id"],
                call_control_id=call_data["call_id"],
                outbound_encoding=call_data["outbound_encoding"],
                inbound_encoding="PCMU",
                api_key=os.getenv("TELNYX_API_KEY", ""),
            ),
        ),
    )
    await run_conversation(transport, caller, sample_rate=8000)


async def run_conversation(
    transport, caller: str, sample_rate: int | None = None, captions: bool = False
) -> None:
    """The conversation itself, independent of how the audio arrives.

    captions=True sends live transcript lines, English translations and booking
    cards to the browser demo page.
    """
    stt, tts, llm = build_services()
    register_tools(llm, BOOK, caller_phone=caller)

    context = LLMContext(
        messages=[
            {"role": "system", "content": system_prompt()},
            {"role": "system", "content": f'Start the call by saying exactly: "{GREETING}"'},
        ],
        tools=TOOLS,
    )
    aggregators = LLMContextAggregatorPair(
        context, user_params=LLMUserAggregatorParams(vad_analyzer=SileroVADAnalyzer())
    )

    processors = [transport.input(), stt]
    if captions:
        translator = Translator()
        processors += [Captions("user", translator), aggregators.user(), llm, Captions("assistant", translator)]
    else:
        processors += [aggregators.user(), llm]
    processors += [tts, transport.output(), aggregators.assistant()]
    pipeline = Pipeline(processors)

    params = PipelineParams(enable_metrics=True)
    if sample_rate:
        params = PipelineParams(
            audio_in_sample_rate=sample_rate, audio_out_sample_rate=sample_rate, enable_metrics=True
        )
    task = PipelineTask(pipeline, params=params)

    @transport.event_handler("on_client_connected")
    async def on_connected(transport, client):
        await task.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def on_disconnected(transport, client):
        logger.info(f"Conversation with {caller} ended")
        await task.cancel()

    await PipelineRunner(handle_sigint=False).run(task)
