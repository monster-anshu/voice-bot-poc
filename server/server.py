import argparse
import asyncio
import multiprocessing
import threading
import uuid
from contextlib import asynccontextmanager

import uvicorn
import zmq
import zmq.asyncio
from fastapi import FastAPI, WebSocket, status
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
from pipecat.runner.types import WebSocketRunnerArguments
from starlette.websockets import WebSocketState

# pipecat
from bot import VoiceBotRunner
from db.mongo.connection import init_db
from db.redis import redisClient
from pipecat_extend.frame.conversation import ConversationInfoFrame
from serializers.utils import parse_telephony_websocket
from services.integration import IntegrationService
from services.voice_agent import VoiceAgentService
from worker import worker_main

background_loop = None


def start_event_loop():
    global background_loop
    background_loop = asyncio.new_event_loop()
    asyncio.set_event_loop(background_loop)
    background_loop.run_forever()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # IMPORTANT: forkserver must be set before all multiprocessing
    multiprocessing.set_start_method("forkserver", force=True)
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
integration_service = IntegrationService()

zmq_ctx = zmq.asyncio.Context()


@app.websocket("/ws/{voice_agent_id}")
async def websocket_endpoint(websocket: WebSocket, voice_agent_id: str):
    if not voice_agent_id:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    voice_agent = await voice_agent_service.getById(id=voice_agent_id)
    if voice_agent is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()

    transport_type, call_data = await parse_telephony_websocket(websocket)

    conversation_frame = ConversationInfoFrame(
        id=call_data["call_id"],
        voice_agent=voice_agent,
        stream_id=call_data["stream_id"],
        user_id=voice_agent.user_id,
    )

    integration = await integration_service.get_credentials(voice_agent=voice_agent)
    print(integration)
    runner_args = WebSocketRunnerArguments(websocket=websocket)
    await websocket.close()
    # await voice_agent_runner.run_bot(runner_args, conversation_frame, integration)
    return

    socket_path = f"/tmp/worker-{uuid.uuid4()}.sock"

    proc = multiprocessing.Process(
        target=worker_main,
        args=(
            socket_path,
            conversation_frame,
            voice_agent,
        ),
        daemon=True,
    )
    proc.start()

    # ZMQ socket (PAIR)
    zmq_sock = zmq_ctx.socket(zmq.PAIR)
    zmq_sock.connect(f"ipc://{socket_path}")

    async def websocket_to_worker():
        try:
            async for msg in websocket.iter_text():
                await zmq_sock.send_string(msg)
        except Exception as e:
            logger.error(f"websocket_to_worker error: {e}")

    async def worker_to_websocket():
        try:
            while True:
                msg = await zmq_sock.recv_string()
                await websocket.send_text(msg)
        except Exception as e:
            logger.error(f"worker_to_websocket error: {e}")

    async def monitor_worker():
        while proc.is_alive():
            await asyncio.sleep(0.1)
        return proc.exitcode

    # Start all tasks FIRST
    tasks = [
        asyncio.create_task(websocket_to_worker()),
        asyncio.create_task(worker_to_websocket()),
        asyncio.create_task(monitor_worker()),
    ]

    # Wait until *any* task finishes
    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

    # Something ended: worker died OR websocket closed OR zmq error
    for task in pending:
        task.cancel()

    try:
        if proc.is_alive():
            proc.terminate()
    except Exception:
        pass

    zmq_sock.close()
    if websocket.client_state == WebSocketState.CONNECTED:
        await websocket.close()


parser = argparse.ArgumentParser()
parser.add_argument("--install-only", action="store_true")
args = parser.parse_args()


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
