import asyncio
from dataclasses import dataclass

import zmq
import zmq.asyncio
from pipecat.runner.types import RunnerArguments


@dataclass
class ZeroMqRunnerArguments(RunnerArguments):
    socket: zmq.asyncio.Socket
