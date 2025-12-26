import asyncio
import threading
import uuid
from contextlib import asynccontextmanager

import ray
import uvicorn
import zmq
import zmq.asyncio
from fastapi import FastAPI, WebSocket, status
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
from pipecat.runner.types import WebSocketRunnerArguments
from starlette.websockets import WebSocketState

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


stream_queues: dict[bytes, asyncio.Queue] = {}
ctx = zmq.asyncio.Context()
socket_url = "ipc:///tmp/dealer-router"

socket = ctx.socket(zmq.ROUTER)
socket.setsockopt(zmq.SNDHWM, 100)
socket.setsockopt(zmq.RCVHWM, 100)
socket.bind(socket_url)


async def zmq_router_loop():
    global socket, stream_queues
    while True:
        identity, _, payload = await socket.recv_multipart()
        queue = stream_queues.get(identity, None)
        if not queue:
            continue

        try:
            queue.put_nowait(payload)
        except asyncio.QueueFull:
            pass


def cleanup_stream(stream_id: bytes):
    queue = stream_queues.pop(stream_id, None)

    if not queue:
        return

    try:
        queue.put_nowait(b"__END__")
    except asyncio.QueueFull:
        pass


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
            dashboard_port=Config.RAY_DASHBOARD_PORT,
            runtime_env={
                "excludes": ["*.wav"],
            },
        )
    else:
        ray.init(
            dashboard_host="0.0.0.0",
            dashboard_port=Config.RAY_DASHBOARD_PORT,
            runtime_env={
                "excludes": ["*.wav"],
            },
        )

    # Create a pool of long-lived workers. Pass any heavy config objects,
    # but keep them serializable or create/load inside actor init.
    warm_pool = [Worker.remote() for _ in range(Config.RAY_POOL_SIZE)]

    # pong = await redisClient.ping()
    # logger.info("Redis connected", pong)

    await init_db()
    logger.info("DB connected")

    zmq_task = asyncio.create_task(zmq_router_loop())

    yield

    await redisClient.aclose()
    await redisClient.connection_pool.disconnect()
    zmq_task.cancel()
    logger.info("Redis disconnected")


async def get_free_actor():
    global warm_pool
    try:
        return warm_pool.pop()
    except:
        return None


async def add_actor(actor):
    if not actor:
        return
    global warm_pool
    warm_pool.append(actor)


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
    worker = None
    stream_id = uuid.uuid4().bytes
    try:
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

        worker = await get_free_actor()

        if not worker:
            logger.warning("not free worker")
            await websocket.send_json(end_answer)
            await websocket.close()
            return

        payload = {
            "conversation_frame": conversation_frame,
            "voice_agent": voice_agent,
            "integration": integration,
        }

        queue = asyncio.Queue(50)
        global stream_queues
        stream_queues[stream_id] = queue

        async def websocket_to_worker():
            global socket
            try:
                async for chunk in websocket.iter_text():
                    await socket.send_multipart([stream_id, b"", chunk.encode("utf-8")])
            finally:
                pass

        async def worker_to_websocket():
            try:
                while True:
                    payload = await queue.get()
                    if payload == b"__END__":
                        break

                    await websocket.send_bytes(payload)
            except Exception as e:
                pass

        tasks = [
            asyncio.create_task(websocket_to_worker()),
            asyncio.create_task(worker_to_websocket()),
        ]

        worker_ref = worker.start.remote(payload, socket_url, stream_id)
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

        for task in pending:
            task.cancel()

        if websocket.client_state == WebSocketState.CONNECTED:
            await websocket.send_json(end_answer)
            await websocket.close()

        await socket.send_multipart([stream_id, b"", b"__END__"])
        await worker_ref

    finally:
        cleanup_stream(stream_id)
        await add_actor(worker)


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
