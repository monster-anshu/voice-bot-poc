from config import Config

Config()

import asyncio
import os
import pickle
import signal
import ssl

import certifi
import zmq
import zmq.asyncio
from loguru import logger

from core.bot import VoiceBotRunner
from db.mongo.connection import init_db
from pipecat_extend.transports.types import ZeroMqRunnerArguments

from .newrelic import setup_newrelic


class ZmqAsyncWorker:
    # Maximum concurrent calls per worker process
    # Adjust based on your memory/CPU per worker
    MAX_CONCURRENT_CALLS = int(os.getenv("MAX_CALLS_PER_WORKER", "1"))

    def __init__(self, router_url: str, worker_id: bytes):
        # SSL setup
        path = certifi.where()
        os.environ["SSL_CERT_FILE"] = path
        os.environ["REQUESTS_CA_BUNDLE"] = path
        ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=path)

        setup_newrelic()

        self.worker_id = worker_id
        self.voice_agent_runner = VoiceBotRunner()

        self.shutdown_event = asyncio.Event()
        self.tasks: set[asyncio.Task] = set()
        self._active_calls = 0
        self._calls_lock = asyncio.Lock()

        # ZMQ setup
        self.ctx = zmq.asyncio.Context.instance()
        self.socket = self.ctx.socket(zmq.DEALER)
        self.socket.setsockopt(zmq.IDENTITY, worker_id)
        # Increase buffer sizes
        self.socket.setsockopt(zmq.SNDHWM, 10000)
        self.socket.setsockopt(zmq.RCVHWM, 10000)
        self.socket.connect(router_url)

        # Catch termination signals
        signal.signal(signal.SIGTERM, lambda *_: self._on_signal())
        signal.signal(signal.SIGINT, lambda *_: self._on_signal())

    def _on_signal(self):
        logger.info(f"Worker {self.worker_id.decode()} received shutdown signal")
        self.shutdown_event.set()

    async def setup(self):
        await init_db()

        logger.info(f"Worker {self.worker_id.decode()} ready")
        await self.socket.send_multipart([pickle.dumps({"cmd": "ready"})])

        main_task = asyncio.create_task(self.run())
        self.tasks.add(main_task)
        await main_task
        await self._shutdown()

    async def run(self):
        try:
            while not self.shutdown_event.is_set():
                try:
                    msg = await asyncio.wait_for(self.socket.recv_multipart(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue

                message = pickle.loads(msg[0])
                cmd = message.get("cmd")

                if cmd == "start":
                    task = asyncio.create_task(self._handle_start(message))
                    self.tasks.add(task)
                    task.add_done_callback(self.tasks.discard)

        except asyncio.CancelledError:
            pass

    async def _handle_start(self, message: dict):
        payload = message["payload"]
        socket_url = message["socket_url"]
        stream_id = message["stream_id"]

        # Track active calls
        async with self._calls_lock:
            self._active_calls += 1

        # Check if this is a LiveKit session or WebSocket session
        runner_args = payload.get("runner_args")

        # Determine the type of runner arguments
        from pipecat_extend.transports.types import LiveKitRunnerArguments

        is_livekit = isinstance(runner_args, LiveKitRunnerArguments)

        success_execution = False
        socket = None

        try:
            if is_livekit:
                # LiveKit session - no ZMQ socket needed
                logger.info(f"Starting LiveKit session {stream_id.decode()}")
                success_execution = await self.voice_agent_runner.run_bot(
                    runner_args=runner_args,
                    conversation_frame=payload["conversation_frame"],
                    integration=payload["integration"],
                )
            else:
                # WebSocket (PSTN) session - needs ZMQ socket for message forwarding
                ctx = zmq.asyncio.Context.instance()
                socket = ctx.socket(zmq.DEALER)
                socket.setsockopt(zmq.IDENTITY, stream_id)
                socket.setsockopt(zmq.SNDHWM, 1000)
                socket.setsockopt(zmq.RCVHWM, 1000)
                socket.setsockopt(zmq.LINGER, 0)
                socket.connect(socket_url)

                runner_args = ZeroMqRunnerArguments(socket=socket)
                success_execution = await self.voice_agent_runner.run_bot(
                    runner_args=runner_args,
                    conversation_frame=payload["conversation_frame"],
                    integration=payload["integration"],
                )
        except asyncio.CancelledError:
            logger.info(f"Bot task {stream_id.decode()} cancelled")
        except Exception:
            logger.exception("Bot Runner failed")
        finally:
            # Cleanup ZMQ socket if it was created
            if socket:
                if not success_execution:
                    try:
                        await socket.send_multipart([b"", b"__END__"])
                    except Exception:
                        pass  # Socket may already be closed
                socket.close(0)

            # Track call completion
            async with self._calls_lock:
                self._active_calls -= 1

            await self.socket.send_multipart([pickle.dumps({"cmd": "done"})])

    async def _shutdown(self):
        logger.info(f"Worker {self.worker_id.decode()} shutting down")

        await asyncio.gather(*self.tasks)

        self.socket.close(0)
        self.ctx.term()

        logger.info(f"Worker {self.worker_id.decode()} exited cleanly")


def start_worker(router_url: str):
    worker_id = str(os.getpid()).encode()
    worker = ZmqAsyncWorker(router_url, worker_id)
    asyncio.run(worker.setup())
