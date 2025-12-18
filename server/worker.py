import asyncio
import contextlib
import os
import ssl

import certifi
import ray
from ray.util.queue import Queue

from bot import VoiceBotRunner
from db.mongo.connection import init_db
from pipecat_extend.transports.types import RayQueueRunnerArguments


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

    @ray.method
    async def start(self, payload: dict, input_queue: Queue):
        output = asyncio.Queue(maxsize=10)

        runner_args = RayQueueRunnerArguments(
            input=input_queue,
            output=output,
        )

        task = asyncio.create_task(
            self.voice_agent_runner.run_bot(
                runner_args=runner_args,
                conversation_frame=payload["conversation_frame"],
                integration=payload["integration"],
            )
        )

        try:
            while True:
                msg = await output.get()
                if msg is None:
                    break
                yield msg
        finally:
            task.cancel()
            with contextlib.suppress(Exception):
                await task

        await task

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
