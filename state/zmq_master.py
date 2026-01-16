import asyncio
import multiprocessing as mp
import pickle

import zmq
import zmq.asyncio
from loguru import logger

from config import Config

from .worker import start_worker

mp.set_start_method("spawn", force=True)


class ZmqMaster:
    def __init__(self):
        self.bind_url = "ipc:///tmp/voicebot.ipc"

        self.ctx = zmq.asyncio.Context.instance()
        self.socket = self.ctx.socket(zmq.ROUTER)
        # Increase buffer sizes for high throughput
        self.socket.setsockopt(zmq.SNDHWM, 10000)
        self.socket.setsockopt(zmq.RCVHWM, 10000)
        self.socket.bind(self.bind_url)

        self.free_workers: set[bytes] = set()
        self.busy_workers: set[bytes] = set()
        self.workers: list[mp.Process] = []
        self._stop_event = asyncio.Event()
        # Lock to ensure thread-safe worker dispatch
        self._dispatch_lock = asyncio.Lock()

        self.create_workers(Config.RAY_POOL_SIZE)

    async def start(self):
        asyncio.create_task(self.run())

    def create_workers(self, count: int):
        for i in range(count):
            p = mp.Process(
                target=start_worker,
                args=[self.bind_url],
                daemon=False,
            )
            p.start()
            self.workers.append(p)

        logger.info(f"Started {count} workers")

    async def run(self):
        """Receive messages from workers"""
        while not self._stop_event.is_set():
            worker_id, raw = await self.socket.recv_multipart()
            msg = pickle.loads(raw)

            cmd = msg.get("cmd")

            if cmd == "ready":
                async with self._dispatch_lock:
                    self.free_workers.add(worker_id)
                logger.info(f"Worker ready: {worker_id}")

            elif cmd == "done":
                async with self._dispatch_lock:
                    self.busy_workers.discard(worker_id)
                    self.free_workers.add(worker_id)
                logger.info(f"Worker done: {worker_id}")

    def has_free(self) -> bool:
        """Check if there are free workers available."""
        return bool(self.free_workers)

    def get_stats(self) -> dict:
        """Get worker pool statistics."""
        return {
            "free": len(self.free_workers),
            "busy": len(self.busy_workers),
            "total": len(self.workers),
        }

    async def start_voicebot(
        self,
        payload: dict,
        socket_url: str,
        stream_id: bytes,
    ):
        # Thread-safe worker acquisition
        async with self._dispatch_lock:
            if not self.free_workers:
                logger.warning("No free workers available")
                return False

            worker_id = self.free_workers.pop()
            self.busy_workers.add(worker_id)

        message = {
            "cmd": "start",
            "payload": payload,
            "socket_url": socket_url,
            "stream_id": stream_id,
        }

        await self.socket.send_multipart([worker_id, pickle.dumps(message)])

        logger.debug(f"Dispatched {stream_id} → {worker_id}")
        return True

    async def shutdown(self):
        """Gracefully shutdown all workers and cleanup sockets"""
        logger.info("Master initiating shutdown...")
        self._stop_event.set()

        # Give workers time to exit
        await asyncio.sleep(1.0)

        # Terminate any remaining processes (failsafe)
        for p in self.workers:
            if p.is_alive():
                logger.warning(f"Force terminating worker {p.pid}")
                p.terminate()
            p.join()

        # Cleanup ZMQ
        self.socket.close(0)
        self.ctx.term()
        logger.info("Master shutdown complete")
