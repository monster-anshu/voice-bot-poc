import argparse
import asyncio
import threading
from contextlib import asynccontextmanager

import torch
import uvicorn
from fastapi import FastAPI, WebSocket, status
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

# pipecat
from pipecat.audio.turn.smart_turn.local_smart_turn_v3 import LocalSmartTurnAnalyzerV3
from pipecat.audio.vad.silero import SileroVADAnalyzer, VADParams
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport

from bot import VoiceBotRunner
from db.mongo.connection import init_db
from db.redis import redisClient
from pipecat_extend.frame.conversation import ConversationInfoFrame
from serializers.acefone import AcefoneFrameSerializer
from serializers.utils import parse_telephony_websocket
from services.voice_agent import VoiceAgentService

background_loop = None


def start_event_loop():
    global background_loop
    background_loop = asyncio.new_event_loop()
    asyncio.set_event_loop(background_loop)
    background_loop.run_forever()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load the ML model
    thread = threading.Thread(target=start_event_loop, daemon=True)
    thread.start()
    pong = await redisClient.ping()
    logger.info("Redis connected", pong)
    await init_db()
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

voice_agent_service = VoiceAgentService()
voice_agent_runner = VoiceBotRunner()


@app.websocket("/ws/{voice_agent_id}")
async def websocket_endpoint(websocket: WebSocket, voice_agent_id: str):
    if not voice_agent_id:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        logger.info("Webhook connection rejected voice_agent_id is not passed")
        return

    voice_agent = await voice_agent_service.getById(id=voice_agent_id)

    if voice_agent is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        logger.info("Webhook connection rejected voice_agent not found")
        return

    await websocket.accept()
    transport_type, call_data = await parse_telephony_websocket(websocket)
    logger.info("WebSocket connection accepted")

    conversation_frame = ConversationInfoFrame(
        id=call_data["call_id"],
        voice_agent=voice_agent,
        stream_id=call_data["stream_id"],
        user_id=voice_agent.user_id,
    )

    serializer = AcefoneFrameSerializer(
        params=AcefoneFrameSerializer.InputParams(
            call_id=conversation_frame.id,
            stream_sid=conversation_frame.stream_id,
            auto_hang_up=True,
        )
    )

    # krisp_filter = KrispFilter()
    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            # audio_in_filter=krisp_filter,
            vad_analyzer=SileroVADAnalyzer(
                params=VADParams(
                    start_secs=0.2,
                    stop_secs=0.2,
                )
            ),
            turn_analyzer=LocalSmartTurnAnalyzerV3(),
            serializer=serializer,
        ),
    )

    await voice_agent_runner.run_bot(
        transport=transport,
        conversation_frame=conversation_frame,
    )


parser = argparse.ArgumentParser()
parser.add_argument("--install-only", action="store_true")
args = parser.parse_args()


async def main():
    if args.install_only:
        print("Install only done")
        torch.hub.load(repo_or_dir="snakers4/silero-vad", model="silero_vad", force_reload=True)
        return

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
