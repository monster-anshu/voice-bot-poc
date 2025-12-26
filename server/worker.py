from config import Config  # noqa: I001

import asyncio
import os
import pickle
import signal
import ssl

import certifi
import zmq
import zmq.asyncio
from loguru import logger

from bot import VoiceBotRunner
from db.mongo.connection import init_db
from pipecat_extend.transports.types import ZeroMqRunnerArguments


class ZmqAsyncWorker:
    def __init__(self, router_url: str, worker_id: bytes):
        # SSL setup (same as before)
        path = certifi.where()
        os.environ["SSL_CERT_FILE"] = path
        os.environ["REQUESTS_CA_BUNDLE"] = path
        ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=path)

        self.worker_id = worker_id
        self.voice_agent_runner = VoiceBotRunner()
        self.stop_flag = False  # 🔹 Stop signal

        # ZMQ setup
        self.ctx = zmq.asyncio.Context.instance()
        self.socket = self.ctx.socket(zmq.DEALER)
        self.socket.setsockopt(zmq.IDENTITY, worker_id)
        self.socket.connect(router_url)

        # Catch termination signals
        signal.signal(signal.SIGTERM, lambda *_: self._signal_stop())
        signal.signal(signal.SIGINT, lambda *_: self._signal_stop())

    def _signal_stop(self):
        logger.info(f"Worker {self.worker_id.decode()} received shutdown signal")
        self.stop_flag = True

    async def setup(self):
        await init_db()
        logger.info(f"Worker {self.worker_id.decode()} ready")
        await self.socket.send_json({"cmd": "ready"})

    async def run(self):
        try:
            await self.setup()

            while not self.stop_flag:
                message = await self.socket.recv_multipart()
                message = message[0]
                message = pickle.loads(message)
                cmd = message.get("cmd")

                if cmd == "start":
                    asyncio.create_task(self._handle_start(message))

        except Exception as e:
            logger.error(f"error on worker.run {e}")
        finally:
            # Cleanup
            self.socket.close(0)
            self.ctx.term()
            logger.info(f"Worker {self.worker_id.decode()} shutdown gracefully")

    async def _handle_start(self, message: dict):
        payload = message["payload"]
        socket_url = message["socket_url"]
        stream_id = message["stream_id"]

        ctx = zmq.asyncio.Context.instance()
        socket = ctx.socket(zmq.DEALER)
        socket.setsockopt(zmq.IDENTITY, stream_id)
        socket.connect(socket_url)

        runner_args = ZeroMqRunnerArguments(socket=socket)

        try:
            await self.voice_agent_runner.run_bot(
                runner_args=runner_args,
                conversation_frame=payload["conversation_frame"],
                integration=payload["integration"],
            )
        except Exception:
            logger.exception("Bot Runner failed")
        finally:
            socket.close(0)
            await self.socket.send_json({"cmd": "done"})


def start_worker(router_url: str):
    worker_id = str(os.getpid()).encode("utf-8")
    worker = ZmqAsyncWorker(router_url, worker_id)
    asyncio.run(worker.run())
