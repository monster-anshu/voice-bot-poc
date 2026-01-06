import asyncio

import zmq
import zmq.asyncio
from loguru import logger

from state import runtime


async def zmq_router_loop():
    while True:
        identity, _, payload = await runtime.socket.recv_multipart()
        queue = runtime.stream_queues.get(identity)
        if not queue:
            continue

        try:
            queue.put_nowait(payload)
        except asyncio.QueueFull:
            logger.warning("Queue full, dropping payload")


def cleanup_stream(stream_id: bytes):
    queue = runtime.stream_queues.pop(stream_id, None)
    if not queue:
        return

    try:
        queue.put_nowait(b"__END__")
    except asyncio.QueueFull:
        pass
