import asyncio
from typing import Dict

import zmq.asyncio

from .zmq_master import ZmqMaster

background_loop: asyncio.AbstractEventLoop | None = None
stream_queues: Dict[bytes, asyncio.Queue] = {}

socket: zmq.asyncio.Socket | None = None
socket_url: str | None = None
zmq_master: ZmqMaster | None = None
