import asyncio
import os
import ssl

import certifi
import ray
import zmq
import zmq.asyncio
from loguru import logger

from bot import VoiceBotRunner
from db.mongo.connection import init_db
from factory.types import Integration
from pipecat_extend.frame.conversation import ConversationInfoFrame
from pipecat_extend.transports.types import ZeroMqRunnerArguments


@ray.remote(num_cpus=0.2)
class Worker:
    def __init__(self):
        path = certifi.where()
        os.environ["SSL_CERT_FILE"] = path
        os.environ["REQUESTS_CA_BUNDLE"] = path

        ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=path)

        self.busy = 0
        self.voice_agent_runner = VoiceBotRunner()
        asyncio.create_task(self._async_init())

    async def _async_init(self):
        await init_db()

    async def wrapper(
        self,
        runner_args: ZeroMqRunnerArguments,
        conversation_frame: ConversationInfoFrame,
        integration: Integration,
    ):
        try:
            await self.voice_agent_runner.run_bot(
                runner_args=runner_args,
                conversation_frame=conversation_frame,
                integration=integration,
            )

        except Exception as e:
            logger.exception("Bot Runner failed", e)

        finally:
            pass

    @ray.method
    async def start(self, payload: dict, socket_url: str, stream_id: bytes):
        ctx = zmq.asyncio.Context()
        socket = ctx.socket(zmq.DEALER)
        socket.setsockopt(zmq.IDENTITY, stream_id)
        socket.connect(socket_url)

        runner_args = ZeroMqRunnerArguments(socket=socket)
        await self.wrapper(
            runner_args=runner_args,
            conversation_frame=payload["conversation_frame"],
            integration=payload["integration"],
        )

    @ray.method
    async def release(self):
        self.busy -= 1

    @ray.method
    def acquire(self):
        self.busy += 1
        return True

    @ray.method
    def is_free(self):
        return self.busy == 0
