import asyncio
from dataclasses import dataclass

import zmq
import zmq.asyncio
from pipecat.runner.types import RunnerArguments
from ray.util.queue import Queue


@dataclass
class ZeroMqRunnerArguments(RunnerArguments):
    socket: zmq.asyncio.Socket


@dataclass
class AsyncIOQueueRunnerArguments(RunnerArguments):
    input: asyncio.Queue
    output: asyncio.Queue


@dataclass
class RayQueueRunnerArguments(RunnerArguments):
    input: Queue
    output: asyncio.Queue
