import argparse
import asyncio
import threading
import uuid
from contextlib import asynccontextmanager

import torch
import uvicorn
import zmq
import zmq.asyncio
from fastapi import FastAPI, WebSocket, status
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

# pipecat
from bot import VoiceBotRunner
from db.mongo.connection import init_db
from db.redis import redisClient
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

    socket_path = f"/tmp/worker-{uuid.uuid4()}.sock"

    proc = await asyncio.create_subprocess_exec(
        "python",
        "worker.py",
        socket_path,
        voice_agent_id,
        call_data["call_id"],
        call_data["stream_id"],
    )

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
        exit_code = await proc.wait()
        logger.error(f"Worker exited with code {exit_code}")
        return exit_code

    # Start all tasks FIRST
    tasks = [
        asyncio.create_task(websocket_to_worker()),
        asyncio.create_task(worker_to_websocket()),
        asyncio.create_task(monitor_worker())
    ]

    # Wait until *any* task finishes
    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

    # Something ended: worker died OR websocket closed OR zmq error
    for task in pending:
        task.cancel()

    # Cleanup
    try:
        if proc.returncode is None:
            proc.terminate()
    except Exception:
        pass

    zmq_sock.close()
    await websocket.close()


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
