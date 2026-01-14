import asyncio
import threading
from contextlib import asynccontextmanager

import zmq
import zmq.asyncio
from loguru import logger
from pipecat.transports.smallwebrtc.connection import IceServer
from pipecat.transports.smallwebrtc.request_handler import SmallWebRTCRequestHandler

from config import Config
from db.mongo.connection import init_db
from state import runtime
from utils.webrtc import generate_turn_credentials

from .event_loop import start_event_loop
from .zmq_router import zmq_router_loop

webrtc_user = generate_turn_credentials("server", 31557600)  # 1 year
small_webrtc_handler = SmallWebRTCRequestHandler(
    ice_servers=[
        IceServer(
            urls=Config.TURN_SERVERS,
            username=webrtc_user.get("username"),
            credential=webrtc_user.get("credential"),
        )
    ],
)


@asynccontextmanager
async def lifespan(app):
    # Background event loop
    thread = threading.Thread(target=start_event_loop, daemon=True)
    thread.start()

    # ZMQ - Audio stream router between API and workers
    ctx = zmq.asyncio.Context()
    runtime.socket_url = "ipc:///tmp/dealer-router"

    runtime.socket = ctx.socket(zmq.ROUTER)
    # Increase buffer sizes for high throughput
    runtime.socket.setsockopt(zmq.SNDHWM, 100000)
    runtime.socket.setsockopt(zmq.RCVHWM, 100000)
    runtime.socket.setsockopt(zmq.LINGER, 0)  # Don't block on close
    runtime.socket.bind(runtime.socket_url)

    await init_db()
    logger.info("DB connected")

    zmq_task = asyncio.create_task(zmq_router_loop())

    yield

    zmq_task.cancel()
    await small_webrtc_handler.close()
