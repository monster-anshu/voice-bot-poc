import asyncio
import sys

import zmq
import zmq.asyncio
from loguru import logger

from bot import VoiceBotRunner
from db.mongo.connection import init_db
from db.mongo.voice_agent import VoiceAgent
from pipecat_extend.frame.conversation import ConversationInfoFrame
from pipecat_extend.transports.types import ZeroMqRunnerArguments
from services.voice_agent import VoiceAgentService


async def worker_main_async(
    socket_path: str,
    conversation_frame: ConversationInfoFrame,
    voice_agent: VoiceAgent,
):
    try:
        logger.info(f"Socket path {socket_path}")
        logger.info(f"Voice agent {voice_agent}")
        logger.info(f"Conversation frame {conversation_frame}")

        ctx = zmq.asyncio.Context()
        socket = ctx.socket(zmq.PAIR)
        socket.bind(f"ipc://{socket_path}")

        runner_args = ZeroMqRunnerArguments(socket=socket)

        await init_db()
        voice_agent_runner = VoiceBotRunner()

        await voice_agent_runner.run_bot(
            runner_args=runner_args,
            conversation_frame=conversation_frame,
        )
    except Exception as err:
        logger.exception("worker error", err)


def worker_main(
    socket_path: str,
    conversation_frame: ConversationInfoFrame,
    voice_agent: VoiceAgent,
):
    asyncio.run(worker_main_async(socket_path, conversation_frame, voice_agent))


if __name__ == "__main__":
    worker_main()
