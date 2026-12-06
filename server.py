"""HTTP entry point.

Telnyx calls POST /texml when a call comes in; the TeXML reply tells it to
stream the call audio to our WebSocket at /ws, where the bot takes over.
"""

import os

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import Response
from pipecat.runner.utils import parse_telephony_websocket

load_dotenv()

from agent.bot import run_bot  # noqa: E402  (needs env loaded first)

app = FastAPI()


@app.post("/texml")
async def texml(request: Request) -> Response:
    host = os.getenv("PUBLIC_HOST") or request.headers["host"]
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Connect>
    <Stream url="wss://{host}/ws" bidirectionalMode="rtp"></Stream>
  </Connect>
  <Pause length="40"/>
</Response>"""
    return Response(content=xml, media_type="application/xml")


@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    transport_type, call_data = await parse_telephony_websocket(websocket)
    if transport_type != "telnyx":
        await websocket.close()
        return
    await run_bot(websocket, call_data)


@app.get("/health")
async def health():
    return {"ok": True}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8765")))
