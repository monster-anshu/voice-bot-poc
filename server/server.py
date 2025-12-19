import asyncio
import threading
from contextlib import asynccontextmanager

import ray
import uvicorn
from fastapi import FastAPI, WebSocket, status
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
from pipecat.runner.types import WebSocketRunnerArguments
from ray.util.queue import Queue
from starlette.websockets import WebSocketState

import utils.worker as utils
from bot import VoiceBotRunner
from config import Config
from db.mongo.connection import init_db
from db.redis import redisClient
from pipecat_extend.frame.conversation import ConversationInfoFrame
from serializers.utils import parse_telephony_websocket
from services.integration import IntegrationService
from services.voice_agent import VoiceAgentService
from worker import Worker

background_loop = None


def start_event_loop():
    global background_loop
    background_loop = asyncio.new_event_loop()
    asyncio.set_event_loop(background_loop)
    background_loop.run_forever()


warm_pool = []


@asynccontextmanager
async def lifespan(app: FastAPI):
    thread = threading.Thread(target=start_event_loop, daemon=True)
    thread.start()

    global warm_pool
    # Connect to Ray cluster or start a local Ray instance
    if Config.RAY_ADDRESS:
        ray.init(
            address=Config.RAY_ADDRESS,
            dashboard_host="0.0.0.0",
            runtime_env={
                "excludes": ["*.wav"],
            },
        )
    else:
        ray.init(
            dashboard_host="0.0.0.0",
            runtime_env={
                "excludes": ["*.wav"],
            },
        )

    # Create a pool of long-lived workers. Pass any heavy config objects,
    # but keep them serializable or create/load inside actor init.
    warm_pool = [Worker.remote() for _ in range(Config.RAY_POOL_SIZE)]

    pong = await redisClient.ping()
    logger.info("Redis connected", pong)
    await init_db()
    logger.info("DB connected", pong)
    yield
    # Clean up the ML models and release the resources
    await redisClient.aclose()
    await redisClient.connection_pool.disconnect()
    logger.info("Redis disconnected")


async def get_free_actor():
    global warm_pool
    for actor in warm_pool:
        free = await actor.is_free.remote()
        if free:
            acquired = await actor.acquire.remote()
            if acquired:
                return actor
    return None  # no free actor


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


@app.get(
    "/api/health",
    tags=["healthcheck"],
    status_code=status.HTTP_200_OK,
)
def get_health():
    return {"status": "ok"}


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
        custom_params=call_data.get("body", dict()),
    )

    end_answer = {
        "event": "end",
        "streamSid": conversation_frame.stream_id,
        "call_id": conversation_frame.id,
    }

    integration = await integration_service.get_credentials(voice_agent=voice_agent)

    if False:
        runner_args = WebSocketRunnerArguments(websocket=websocket)
        await voice_agent_runner.run_bot(runner_args, conversation_frame, integration)
        return

    payload = {
        "conversation_frame": conversation_frame,
        "voice_agent": voice_agent,
        "integration": integration,
    }

    input_queue = Queue(maxsize=10)

    worker = await get_free_actor()

    if not worker:
        logger.warning("not free worker")
        await websocket.send_json(end_answer)
        await websocket.close()
        return

    worker_ref = worker.start.remote(payload, input_queue)

    tasks = [
        asyncio.create_task(utils.websocket_to_worker(websocket, input_queue)),
        asyncio.create_task(utils.worker_to_websocket(websocket, worker_ref)),
    ]

    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

    for task in pending:
        task.cancel()

    try:
        worker.release.remote()

        while not input_queue.empty():
            input_queue.get_nowait()

        input_queue.shutdown(force=False)

    except Exception as e:
        logger.error(f"queue release error {e}")

    if websocket.client_state == WebSocketState.CONNECTED:
        await websocket.send_json(end_answer)
        await websocket.close()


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
