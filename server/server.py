#
# Copyright (c) 2025, Daily
#
# SPDX-License-Identifier: BSD 2-Clause License
#
import asyncio
from contextlib import asynccontextmanager

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

# pipecat
from pipecat.audio.turn.smart_turn.local_smart_turn_v3 import LocalSmartTurnAnalyzerV3
from pipecat.audio.vad.silero import SileroVADAnalyzer, VADParams
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport

from bot import ConversationInfo, run_bot
from db.redis import redisClient
from serializers.acefone import AcefoneFrameSerializer
from serializers.utils import parse_telephony_websocket

# Load environment variables
load_dotenv(override=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load the ML model
    pong = await redisClient.ping()
    logger.info("Redis connected", pong)
    yield
    # Clean up the ML models and release the resources
    await redisClient.aclose()
    await redisClient.connection_pool.disconnect()
    logger.info("Redis disconnected")


# Initialize FastAPI app with lifespan manager
app = FastAPI(lifespan=lifespan)

# Configure CORS to allow requests from any origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    logger.info("WebSocket connection accepted")
    transport_type, call_data = await parse_telephony_websocket(websocket)

    info = ConversationInfo(id=call_data["call_id"], streamId=call_data["stream_id"])

    serializer = AcefoneFrameSerializer(
        params=AcefoneFrameSerializer.InputParams(
            call_id=info.id,
            stream_sid=info.streamId,
            auto_hang_up=True,
        )
    )

    # krisp_filter = KrispFilter()
    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            # audio_in_filter=krisp_filter,
            audio_out_enabled=True,
            add_wav_header=False,
            vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.2)),
            turn_analyzer=LocalSmartTurnAnalyzerV3(),
            serializer=serializer,
        ),
    )

    await run_bot(transport=transport, info=info)


async def main():
    tasks = []
    try:
        config = uvicorn.Config(app, host="0.0.0.0", port=3000)
        server = uvicorn.Server(config)
        tasks.append(server.serve())

        await asyncio.gather(*tasks)
    except asyncio.CancelledError:
        print("Tasks cancelled (probably due to shutdown).")


if __name__ == "__main__":
    asyncio.run(main())
