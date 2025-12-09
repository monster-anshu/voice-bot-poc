import asyncio
import sys

import zmq
import zmq.asyncio
from loguru import logger

from bot import VoiceBotRunner
from db.mongo.connection import init_db
from pipecat_extend.frame.conversation import ConversationInfoFrame
from pipecat_extend.transports.types import ZeroMqRunnerArguments
from services.voice_agent import VoiceAgentService

# Remove default stderr logger
logger.remove()

# Add file-based logging
logger.add(
    "worker.log",
    # rotation="10 MB",        # rotate after 10MB
    # retention="7 days",      # keep logs for 7 days
    # compression="zip",       # compress old logs
    # enqueue=False,            # thread/process safe
    backtrace=True,  # show full error trace
    diagnose=True,  # show variable values
)


async def main():
    try:
        socket_path = sys.argv[1]
        voice_agent_id = sys.argv[2]
        call_id = sys.argv[3]
        stream_id = sys.argv[4]

        logger.info(f"Socket path {socket_path}")
        logger.info(f"voice_agent_id {voice_agent_id}")
        logger.info(f"call_id {call_id}")
        logger.info(f"stream_id {stream_id}")
        
        ctx = zmq.asyncio.Context()
        socket = ctx.socket(zmq.PAIR)
        socket.bind(f"ipc://{socket_path}")

        runner_args = ZeroMqRunnerArguments(socket=socket)

        await init_db()
        voice_agent_service = VoiceAgentService()
        voice_agent_runner = VoiceBotRunner()

        voice_agent = await voice_agent_service.getById(id=voice_agent_id)

        conversation_frame = ConversationInfoFrame(
            id=call_id,
            voice_agent=voice_agent,
            stream_id=stream_id,
            user_id=voice_agent.user_id,
        )

        await voice_agent_runner.run_bot(
            runner_args=runner_args,
            conversation_frame=conversation_frame,
        )
    except Exception as err:
        logger.exception("worker error", err)


if __name__ == "__main__":
    asyncio.run(main())
