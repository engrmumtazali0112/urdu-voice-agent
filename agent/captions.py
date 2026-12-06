"""Live captions for the browser demo.

Sends each line of the conversation to the web page as it happens, followed a
moment later by an English translation, plus a card when a booking is made.
Only used by local.py; phone calls don't need it.
"""

from __future__ import annotations

import asyncio
import os
import uuid

from loguru import logger
from openai import AsyncOpenAI
from pipecat.frames.frames import (
    Frame,
    FunctionCallResultFrame,
    InterruptionFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMTextFrame,
    TranscriptionFrame,
)
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.processors.frameworks.rtvi import RTVIServerMessageFrame


class Translator:
    def __init__(self):
        self._client = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
        self._model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

    async def to_english(self, text: str) -> str:
        resp = await self._client.chat.completions.create(
            model=self._model,
            temperature=0,
            messages=[
                {
                    "role": "system",
                    "content": "Translate this line from a phone call into natural English. "
                    "If it is already English, return it unchanged. Reply with the translation only.",
                },
                {"role": "user", "content": text},
            ],
        )
        return resp.choices[0].message.content.strip()


class Captions(FrameProcessor):
    """Place one after STT (role="user") and one after the LLM (role="assistant")."""

    def __init__(self, role: str, translator: Translator):
        super().__init__()
        self._role = role
        self._translator = translator
        self._buffer: list[str] = []
        self._tasks: set[asyncio.Task] = set()

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        await super().process_frame(frame, direction)

        if self._role == "user" and isinstance(frame, TranscriptionFrame) and frame.text.strip():
            await self._line(frame.text.strip())
        elif self._role == "assistant":
            if isinstance(frame, LLMFullResponseStartFrame):
                self._buffer = []
            elif isinstance(frame, LLMTextFrame):
                self._buffer.append(frame.text)
            elif isinstance(frame, (LLMFullResponseEndFrame, InterruptionFrame)):
                text = "".join(self._buffer).strip()
                self._buffer = []
                if text:
                    await self._line(text)
            elif isinstance(frame, FunctionCallResultFrame) and frame.function_name == "book_appointment":
                if isinstance(frame.result, dict) and frame.result.get("booked"):
                    await self._send({"type": "booking", **frame.result})

        await self.push_frame(frame, direction)

    async def _line(self, text: str):
        line_id = uuid.uuid4().hex
        await self._send({"type": "line", "id": line_id, "role": self._role, "text": text})
        task = asyncio.create_task(self._translate(line_id, text))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _translate(self, line_id: str, text: str):
        try:
            english = await self._translator.to_english(text)
        except Exception as e:  # captions are a nice-to-have; never break the call
            logger.warning(f"Translation failed: {e}")
            return
        await self._send({"type": "translation", "id": line_id, "text": english})

    async def _send(self, data: dict):
        await self.push_frame(RTVIServerMessageFrame(data=data))
