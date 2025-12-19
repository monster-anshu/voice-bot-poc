from fastapi import WebSocket
from loguru import logger
from ray import ObjectRef
from ray.util.queue import Queue


async def websocket_to_worker(websocket: WebSocket, input_queue: Queue):
    try:
        async for msg in websocket.iter_text():
            await input_queue.put_async(msg)
    except Exception as e:
        logger.error(f"websocket_to_worker error: {e}")

    await input_queue.put_async(None)


async def worker_to_websocket(websocket: WebSocket, worker_ref: ObjectRef):
    try:
        async for ref in worker_ref:
            value = await ref
            if value is None:
                break
            await websocket.send_text(str(value))
    except Exception as e:
        logger.error(f"websocket_to_worker error: {e}")
