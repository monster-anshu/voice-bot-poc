from config import Config

Config()

import uuid
from datetime import datetime

from pipecat.runner.types import SmallWebRTCRunnerArguments

from core.bot import VoiceBotRunner
from db.mongo.connection import init_db
from pipecat_extend.frame.conversation import (
    CallType,
    ConversationInfoFrame,
    ConversationPermissions,
)
from services.integration import IntegrationService


async def bot(runner_args: SmallWebRTCRunnerArguments):
    """Main bot entry point."""
    await init_db()
    integration_service = IntegrationService()
    voice_agent, integration = await integration_service.get_static_integration()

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

    await voice_agent_runner.run_bot(
        runner_args=runner_args,
        conversation_frame=conversation_frame,
        integration=integration,
    )


if __name__ == "__main__":
    from pipecat.runner.run import main

    voice_agent_runner = VoiceBotRunner()
    main()
