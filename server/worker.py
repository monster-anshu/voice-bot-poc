import asyncio

import ray
import zmq
import zmq.asyncio
from loguru import logger

from bot import VoiceBotRunner
from db.mongo.connection import init_db
from pipecat_extend.transports.types import ZeroMqRunnerArguments


class WorkerInternal:
    def __init__(self):
        self.busy = False
        self.in_q = asyncio.Queue()
        self.out_q = asyncio.Queue()
        self.running = False
        self.voice_agent_runner = VoiceBotRunner()
        asyncio.create_task(self._async_init())

    async def _async_init(self):
        await init_db()

    async def start(self, payload: dict):
        """Start the worker loop."""
        if self.running:
            logger.warning("Worker already running")
            return False

        self.busy = True
        self.running = True

        socket_path = payload.get("socket_path")
        voice_agent = payload.get("voice_agent")
        conversation_frame = payload.get("conversation_frame")
        integration = payload.get("integration")

        logger.info(f"Socket path {socket_path}")
        logger.info(f"Voice agent {voice_agent}")
        logger.info(f"Conversation frame {conversation_frame}")

        # ZeroMQ setup
        ctx = zmq.asyncio.Context.instance()
        socket = ctx.socket(zmq.PAIR)
        socket.bind(f"ipc://{socket_path}")

        runner_args = ZeroMqRunnerArguments(socket=socket)

        await self.voice_agent_runner.run_bot(
            runner_args=runner_args,
            conversation_frame=conversation_frame,
            integration=integration,
        )

        self.release()

    def acquire(self):
        """Mark the worker as busy if free."""
        if self.busy:
            return False
        self.busy = True
        return True

    def release(self):
        """Mark worker as available."""
        self.busy = False
        self.running = False
        return True

    def is_free(self):
        return not self.busy


Worker = ray.remote(WorkerInternal)
