import asyncio
import uuid

from fastapi import APIRouter, BackgroundTasks, WebSocket, status
from loguru import logger
from pipecat.runner.types import WebSocketRunnerArguments
from starlette.websockets import WebSocketState

from core.bot import VoiceBotRunner
from pipecat_extend.frame.conversation import (
    CallType,
    ConversationInfoFrame,
    ConversationPermissions,
)
from serializers.utils import parse_telephony_websocket
from services.integration import IntegrationService
from services.voice_agent import VoiceAgentService
from state import runtime
from state.zmq_router import cleanup_stream

router = APIRouter()
voice_agent_service = VoiceAgentService()
integration_service = IntegrationService()
runner = VoiceBotRunner()


@router.websocket("/ws/{voice_agent_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    voice_agent_id: str,
    background_tasks: BackgroundTasks,
):
    stream_id = uuid.uuid4().bytes

    try:
        voice_agent = await voice_agent_service.getById(id=voice_agent_id)
        if not voice_agent:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

        await websocket.accept()
        _, call_data = await parse_telephony_websocket(websocket)

        conversation = ConversationInfoFrame(
            id=call_data["call_id"],
            voice_agent=voice_agent,
            stream_id=call_data["stream_id"],
            user_id=voice_agent.user_id,
            custom_params=call_data.get("body", {}),
            call_type=CallType.PSTN,
            permissions=ConversationPermissions(transfer_tool=True),
        )

        end_answer = {
            "event": "end",
            "streamSid": conversation.stream_id,
            "call_id": conversation.id,
        }

        integration = await integration_service.get_credentials(voice_agent)

        if False:
            runner_args = WebSocketRunnerArguments(websocket=websocket)
            await runner.run_bot(runner_args, conversation, integration)
            return

        worker = runtime.zmq_master.has_free()

        if not worker:
            logger.warning("not free worker")
            await websocket.send_json(end_answer)
            await websocket.close()
            return

        queue = asyncio.Queue(100)
        runtime.stream_queues[stream_id] = queue

        async def websocket_to_worker():
            async for chunk in websocket.iter_text():
                await runtime.socket.send_multipart([stream_id, b"", chunk.encode()])

        async def worker_to_websocket():
            try:
                while websocket.client_state == WebSocketState.CONNECTED:
                    payload = await queue.get()
                    if not payload or payload == b"__END__":
                        break
                    await websocket.send_bytes(payload)
            except Exception as e:
                logger.exception("unable to send message to websocket", e)

        tasks = [
            asyncio.create_task(websocket_to_worker()),
            asyncio.create_task(worker_to_websocket()),
        ]

        await runtime.zmq_master.start_voicebot(
            {
                "conversation_frame": conversation,
                "voice_agent": voice_agent,
                "integration": integration,
            },
            runtime.socket_url,
            stream_id,
        )

        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)

        for task in pending:
            task.cancel()

        if websocket.client_state == WebSocketState.CONNECTED:
            await websocket.send_json(end_answer)
            await websocket.close()

        await runtime.socket.send_multipart([stream_id, b"", b"__END__"])

    finally:
        await cleanup_stream(stream_id)
