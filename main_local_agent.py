from config import Config

Config()

import asyncio
import os
import uuid
from datetime import datetime

from loguru import logger

from core.bot import VoiceBotRunner
from db.mongo.connection import init_db
from pipecat_extend.frame.conversation import (
    CallType,
    ConversationInfoFrame,
    ConversationPermissions,
)
from pipecat_extend.transports.types import LiveKitRunnerArguments
from services.integration import IntegrationService
from services.voice_agent import VoiceAgentService


async def main():
    room_name = os.getenv("LIVEKIT_ROOM_NAME")
    agent_token = os.getenv("LIVEKIT_TOKEN")
    room_url = os.getenv("LIVEKIT_URL")
    voice_agent_id = os.getenv("VOICE_AGENT_ID")

    if not room_name or not agent_token or not room_url or not voice_agent_id:
        raise ValueError("Missing LiveKit configuration")

    await init_db()
    voice_agent_service = VoiceAgentService()
    integration_service = IntegrationService()
    voice_agent_runner = VoiceBotRunner()

    voice_agent = await voice_agent_service.getById(id=voice_agent_id)

    if not voice_agent:
        raise ValueError("Voice agent not found")

    integration = await integration_service.get_credentials(voice_agent=voice_agent)

    if not integration:
        raise ValueError("Integration not found")

    runner_args = LiveKitRunnerArguments(
        room_name=room_name,
        url=room_url,
        token=agent_token,
    )

    call_id = str(uuid.uuid4())

    body_data = dict()
    body_data["call_id"] = call_id
    now = datetime.now()
    body_data["call_time"] = now.strftime("%H:%M:%S")
    body_data["call_date"] = now.strftime("%b %d %Y")
    body_data["call_datetime_iso"] = now.isoformat()
    body_data["call_datetime"] = now.strftime("%b %d %Y, %H:%M:%S")

    conversation_frame = ConversationInfoFrame(
        id=call_id,
        voice_agent=voice_agent,
        stream_id=call_id + "_STREAM",
        user_id=voice_agent.user_id,
        custom_params=body_data,
        call_type=CallType.WEB,
        permissions=ConversationPermissions(transfer_tool=False),
    )

    try:
        await voice_agent_runner.run_bot(
            runner_args=runner_args,
            conversation_frame=conversation_frame,
            integration=integration,
        )
    except Exception as e:
        logger.exception("Error in Agent", e)
    finally:
        logger.info("Agent exited")


if __name__ == "__main__":
    asyncio.run(main())
