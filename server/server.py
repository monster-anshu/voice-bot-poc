from config import Config

Config()

import asyncio
import threading
import uuid
from contextlib import asynccontextmanager

import uvicorn
import zmq
import zmq.asyncio
from fastapi import BackgroundTasks, FastAPI, WebSocket, status
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
from pipecat.runner.types import SmallWebRTCRunnerArguments, WebSocketRunnerArguments
from pipecat.transports.smallwebrtc.request_handler import (
    SmallWebRTCPatchRequest,
    SmallWebRTCRequest,
    SmallWebRTCRequestHandler,
)
from starlette.websockets import WebSocketState

from bot import VoiceBotRunner
from db.mongo.connection import init_db
from db.redis import redisClient
from pipecat_extend.frame.conversation import ConversationInfoFrame
from serializers.utils import parse_telephony_websocket
from services.integration import IntegrationService
from services.voice_agent import VoiceAgentService
from zmq_master import ZmqMaster

background_loop = None

# Initialize the SmallWebRTC request handler
small_webrtc_handler: SmallWebRTCRequestHandler = SmallWebRTCRequestHandler()


def start_event_loop():
    global background_loop
    background_loop = asyncio.new_event_loop()
    asyncio.set_event_loop(background_loop)
    background_loop.run_forever()


stream_queues: dict[bytes, asyncio.Queue] = {}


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


@asynccontextmanager
async def lifespan(app: FastAPI):
    thread = threading.Thread(target=start_event_loop, daemon=True)
    thread.start()

    ctx = zmq.asyncio.Context()
    global socket, socket_url
    socket_url = "ipc:///tmp/dealer-router"

    socket = ctx.socket(zmq.ROUTER)
    socket.setsockopt(zmq.SNDHWM, 100)
    socket.setsockopt(zmq.RCVHWM, 100)
    socket.bind(socket_url)

    # pong = await redisClient.ping()
    # logger.info("Redis connected", pong)

    await init_db()
    logger.info("DB connected")

    zmq_task = asyncio.create_task(zmq_router_loop())

    yield

    # await redisClient.aclose()
    # await redisClient.connection_pool.disconnect()
    zmq_task.cancel()
    await small_webrtc_handler.close()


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
async def websocket_endpoint(
    websocket: WebSocket,
    voice_agent_id: str,
    background_tasks: BackgroundTasks,
):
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

        worker = zmq_master.has_free()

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
        global stream_queues, socket_url
        stream_queues[stream_id] = queue

        async def websocket_to_worker():
            global socket
            try:
                async for chunk in websocket.iter_text():
                    await socket.send_multipart([stream_id, b"", chunk.encode("utf-8")])
            except Exception as e:
                logger.error(f"error in websocket_to_worker {e}")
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
                logger.error(f"error in worker_to_websocket {e}")

        tasks = [
            asyncio.create_task(websocket_to_worker()),
            asyncio.create_task(worker_to_websocket()),
        ]

        await zmq_master.start_voicebot(payload, socket_url, stream_id)

        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

        for task in pending:
            task.cancel()

        if websocket.client_state == WebSocketState.CONNECTED:
            await websocket.send_json(end_answer)
            await websocket.close()

        await socket.send_multipart([stream_id, b"", b"__END__"])
    finally:
        cleanup_stream(stream_id)


@app.post("/api/offer")
async def offer(
    request: SmallWebRTCRequest,
    background_tasks: BackgroundTasks,
    voice_agent_id=None,
):
    call_id = str(uuid.uuid4())

    """Handle WebRTC offer requests via SmallWebRTCRequestHandler."""
    if not voice_agent_id:
        return

    voice_agent = await voice_agent_service.getById(id=voice_agent_id)

    if voice_agent is None:
        return

    integration = await integration_service.get_credentials(voice_agent=voice_agent)

    conversation_frame = ConversationInfoFrame(
        id=call_id,
        voice_agent=voice_agent,
        stream_id=call_id + "_STREAM",
        user_id=voice_agent.user_id,
        custom_params=dict(),
    )

    # Prepare runner arguments with the callback to run your bot
    async def webrtc_connection_callback(connection):
        runner_args = SmallWebRTCRunnerArguments(webrtc_connection=connection)
        background_tasks.add_task(
            voice_agent_runner.run_bot,
            runner_args,
            conversation_frame,
            integration,
        )

    # Delegate handling to SmallWebRTCRequestHandler
    answer = await small_webrtc_handler.handle_web_request(
        request=request,
        webrtc_connection_callback=webrtc_connection_callback,
    )

    return answer


@app.patch("/api/offer")
async def ice_candidate(
    request: SmallWebRTCPatchRequest,
    voice_agent_id=None,
):
    logger.debug(f"Received patch request: {request}")
    if not voice_agent_id:
        return {"status": False}

    await small_webrtc_handler.handle_patch_request(request)
    return {"status": "success"}


async def main():
    global zmq_master
    tasks = []
    try:
        zmq_master = ZmqMaster()
        await zmq_master.start()
        config = uvicorn.Config(app, host="0.0.0.0", port=3000)
        server = uvicorn.Server(config)
        tasks.append(server.serve())
        await asyncio.gather(*tasks)
        await zmq_master.shutdown()
    except asyncio.CancelledError:
        print("Tasks cancelled (probably due to shutdown).")


if __name__ == "__main__":
    asyncio.run(main())
