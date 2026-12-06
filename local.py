"""Talk to the agent from your browser, no phone line needed.

    python local.py

then open http://localhost:7860 and press Call. Same prompt, tools and voice as
the phone version; only the audio transport is different. The page also shows a
live transcript with English translations, and a card when a booking is made.
"""

import os
from pathlib import Path

import uvicorn
from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI
from fastapi.staticfiles import StaticFiles

load_dotenv()

from pipecat.transports.base_transport import TransportParams  # noqa: E402
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection  # noqa: E402
from pipecat.transports.smallwebrtc.request_handler import (  # noqa: E402
    SmallWebRTCPatchRequest,
    SmallWebRTCRequest,
    SmallWebRTCRequestHandler,
)
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport  # noqa: E402

from agent.bot import run_conversation  # noqa: E402

app = FastAPI()
webrtc = SmallWebRTCRequestHandler()


async def start_conversation(connection: SmallWebRTCConnection):
    transport = SmallWebRTCTransport(
        webrtc_connection=connection,
        params=TransportParams(audio_in_enabled=True, audio_out_enabled=True),
    )
    await run_conversation(transport, caller="browser", captions=True)


@app.post("/api/offer")
async def offer(request: SmallWebRTCRequest, background_tasks: BackgroundTasks):
    async def on_connection(connection: SmallWebRTCConnection):
        background_tasks.add_task(start_conversation, connection)

    return await webrtc.handle_web_request(request, on_connection)


@app.patch("/api/offer")
async def ice_candidate(request: SmallWebRTCPatchRequest):
    await webrtc.handle_patch_request(request)
    return {"status": "ok"}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="web")


if __name__ == "__main__":
    port = int(os.getenv("LOCAL_PORT", "7860"))
    print(f"\n  Open http://localhost:{port} and press Call.\n")
    uvicorn.run(app, host="localhost", port=port)
