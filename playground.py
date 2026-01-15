from config import Config

Config()

from pipecat.runner.types import (
    SmallWebRTCRunnerArguments,
)
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection

from core.bot import VoiceBotRunner
from db.mongo.connection import init_db
from pipecat_extend.frame.conversation import ConversationInfoFrame, ConversationPermissions
from services.integration import IntegrationService


async def bot(runner_args: SmallWebRTCRunnerArguments):
    """Main bot entry point."""
    await init_db()
    integration_service = IntegrationService()
    voice_agent, integration = await integration_service.get_static_integration()

    webrtc_connection: SmallWebRTCConnection = runner_args.webrtc_connection

    conversation_frame = ConversationInfoFrame(
        id=webrtc_connection.pc_id,
        voice_agent=voice_agent,
        stream_id=webrtc_connection.pc_id + "_STREAM",
        user_id=voice_agent.user_id,
        custom_params=dict(),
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
