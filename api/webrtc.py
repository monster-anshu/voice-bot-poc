import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException
from loguru import logger
from pipecat.runner.livekit import generate_token, generate_token_with_agent

from config import Config
from pipecat_extend.frame.conversation import (
    CallType,
    ConversationInfoFrame,
    ConversationPermissions,
)
from pipecat_extend.transports.types import LiveKitRunnerArguments
from services.integration import IntegrationService
from services.voice_agent import VoiceAgentService
from state import runtime

router = APIRouter()
voice_agent_service = VoiceAgentService()
integration_service = IntegrationService()


@router.get("/webrtc/api/offer")
async def offer(
    voice_agent_id: str | None = None,
):
    if not voice_agent_id:
        raise HTTPException(status_code=400, detail="voice_agent_id is required")

    voice_agent = await voice_agent_service.getById(id=voice_agent_id)
    if not voice_agent:
        raise HTTPException(status_code=404, detail="Voice agent not found")

    # Check for available workers
    if not runtime.zmq_master or not runtime.zmq_master.has_free():
        logger.warning("No free workers available for WebRTC session")
        raise HTTPException(status_code=503, detail="No available workers")

    # Generate LiveKit room and tokens
    room_name = str(voice_agent.user_id) + "_agent_room"
    agent_token = generate_token_with_agent(
        room_name=room_name,
        participant_name="Agent",
        api_key=Config.LIVEKIT_API_KEY,
        api_secret=Config.LIVEKIT_API_SECRET,
    )

    user_token = generate_token(
        room_name=room_name,
        participant_name="User",
        api_key=Config.LIVEKIT_API_KEY,
        api_secret=Config.LIVEKIT_API_SECRET,
    )
    room_url = Config.LIVEKIT_URL

    # Create conversation context
    call_id = str(uuid.uuid4())
    stream_id = (call_id + "_STREAM").encode()

    now = datetime.now()
    body_data = {
        "call_id": call_id,
        "call_time": now.strftime("%H:%M:%S"),
        "call_date": now.strftime("%b %d %Y"),
        "call_datetime_iso": now.isoformat(),
        "call_datetime": now.strftime("%b %d %Y, %H:%M:%S"),
    }

    conversation_frame = ConversationInfoFrame(
        id=call_id,
        voice_agent=voice_agent,
        stream_id=call_id + "_STREAM",
        user_id=voice_agent.user_id,
        custom_params=body_data,
        call_type=CallType.WEB,
        permissions=ConversationPermissions(transfer_tool=False),
    )

    # Get integration credentials
    integration = await integration_service.get_credentials(voice_agent)
    if not integration:
        raise HTTPException(status_code=500, detail="Integration credentials not found")

    # Create LiveKit runner arguments
    runner_args = LiveKitRunnerArguments(
        room_name=room_name,
        token=agent_token,
        url=room_url,
    )

    # Dispatch to worker pool
    try:
        success = await runtime.zmq_master.start_voicebot(
            {
                "conversation_frame": conversation_frame,
                "voice_agent": voice_agent,
                "integration": integration,
                "runner_args": runner_args,
            },
            runtime.socket_url,
            stream_id,
        )

        if not success:
            raise HTTPException(status_code=503, detail="Failed to dispatch to worker")

        logger.info(f"Dispatched LiveKit session {call_id} to worker pool")

    except Exception as e:
        logger.exception("Error dispatching to worker pool", e)
        raise HTTPException(status_code=500, detail=f"Failed to start bot: {e}")

    return {
        "room": room_name,
        "token": user_token,
        "url": Config.LIVEKIT_URL,
    }
