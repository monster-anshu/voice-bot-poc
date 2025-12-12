import asyncio

import ray

from bot import VoiceBotRunner
from db.mongo.connection import init_db
from pipecat_extend.transports.types import AsyncIOQueueRunnerArguments


class WorkerInternal:
    def __init__(self):
        import os
        import ssl
        import sys

        import certifi

        path = certifi.where()
        os.environ["SSL_CERT_FILE"] = path
        os.environ["REQUESTS_CA_BUNDLE"] = path

        ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=path)
        self.busy = False
        self.input = asyncio.Queue()
        self.output = asyncio.Queue()
        self.voice_agent_runner = VoiceBotRunner()
        self.task = None
        asyncio.create_task(self._async_init())

    async def _async_init(self):
        await init_db()

    @ray.method
    async def start(self, payload: dict):
        self.busy = True

        runner_args = AsyncIOQueueRunnerArguments(input=self.input, output=self.output)

        # DON'T AWAIT — RUN IN BACKGROUND
        self.task = asyncio.create_task(
            self.voice_agent_runner.run_bot(
                runner_args=runner_args,
                conversation_frame=payload["conversation_frame"],
                integration=payload["integration"],
            )
        )

    @ray.method
    async def reset(self):
        # Cancel bot loop
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except:
                pass
            self.task = None

        # Unblock queues
        await self.input.put(None)
        await self.output.put(None)

        # Drain
        while not self.input.empty():
            self.input.get_nowait()

        while not self.output.empty():
            self.output.get_nowait()

        self.busy = False

    @ray.method
    async def push(self, msg: str):
        await self.input.put(msg)

    @ray.method
    async def pull(self):
        return await self.output.get()

    @ray.method
    def acquire(self):
        if self.busy:
            return False
        self.busy = True
        return True

    @ray.method
    def is_free(self):
        return not self.busy


Worker = ray.remote(WorkerInternal)
