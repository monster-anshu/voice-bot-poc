import asyncio
import os
import ssl
from contextlib import asynccontextmanager

import certifi
import ray
import uvicorn
from fastapi import FastAPI, WebSocket
from loguru import logger
from ray.util.queue import Queue


@ray.remote(num_cpus=0.2)
class WorkerTest:
    def __init__(self):
        path = certifi.where()
        os.environ["SSL_CERT_FILE"] = path
        os.environ["REQUESTS_CA_BUNDLE"] = path

        ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=path)

    async def receive(self, queue: Queue):
        while True:
            msg: str = await queue.get_async()
            if msg is None:
                break
            yield msg

    @ray.method
    async def start(self, payload: dict, input_queue: Queue):
        async for value in self.receive(input_queue):
            yield value


@asynccontextmanager
async def lifespan(app: FastAPI):
    global worker
    ray.init(
        runtime_env={
            "excludes": ["*.wav"],
        },
    )

    worker = WorkerTest.remote()

    yield


app = FastAPI(lifespan=lifespan)


@app.websocket("/test")
async def websocket_test_endpoint(websocket: WebSocket):
    global worker

    await websocket.accept()
    input_queue = Queue(maxsize=10)

    worker_ref = worker.start.remote(dict(), input_queue)

    async def websocket_to_worker():
        try:
            async for msg in websocket.iter_text():
                await input_queue.put_async(msg)
        except Exception as e:
            logger.error(f"websocket_to_worker error: {e}")

    async def worker_to_websocket():
        async for ref in worker_ref:
            value = await ref
            await websocket.send_text(str(value))

    tasks = [
        asyncio.create_task(websocket_to_worker()),
        asyncio.create_task(worker_to_websocket()),
    ]

    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

    for task in pending:
        task.cancel()

    await input_queue.put_async(None)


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
