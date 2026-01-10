import uuid
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks
from pipecat.runner.types import SmallWebRTCRunnerArguments
from pipecat.transports.smallwebrtc.request_handler import (
    SmallWebRTCPatchRequest,
    SmallWebRTCRequest,
)

from core.bot import VoiceBotRunner
from pipecat_extend.frame.conversation import ConversationInfoFrame, ConversationPermissions
from services.integration import IntegrationService
from services.voice_agent import VoiceAgentService
from state.lifespan import small_webrtc_handler
from utils.webrtc import generate_turn_credentials

router = APIRouter()
voice_agent_service = VoiceAgentService()
integration_service = IntegrationService()
runner = VoiceBotRunner()


@router.get("/webrtc/api/creds")
async def creds():
    creds = generate_turn_credentials("test", 600)
    return creds


@router.post("/webrtc/api/offer")
async def offer(
    request: SmallWebRTCRequest,
    background_tasks: BackgroundTasks,
    voice_agent_id: str | None = None,
):
    if not voice_agent_id:
        return

    voice_agent = await voice_agent_service.getById(id=voice_agent_id)
    if not voice_agent:
        return

    integration = await integration_service.get_credentials(voice_agent)
    call_id = str(uuid.uuid4())
    call_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conversation = ConversationInfoFrame(
        id=call_id,
        voice_agent=voice_agent,
        stream_id=f"{call_id}_STREAM",
        user_id=voice_agent.user_id,
        custom_params={
            "call_id": call_id,
            "call_time": call_time,
        },
        permissions=ConversationPermissions(transfer_tool=False),
    )

    async def callback(connection):
        args = SmallWebRTCRunnerArguments(webrtc_connection=connection)
        background_tasks.add_task(runner.run_bot, args, conversation, integration)

    return await small_webrtc_handler.handle_web_request(request, callback)


@router.patch("/webrtc/api/offer")
async def ice_candidate(request: SmallWebRTCPatchRequest, voice_agent_id: str | None = None):
    if not voice_agent_id:
        return {"status": False}

    await small_webrtc_handler.handle_patch_request(request)
    return {"status": "success"}
