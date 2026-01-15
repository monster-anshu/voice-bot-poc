import asyncio
import os
import subprocess

from fastapi import APIRouter, HTTPException
from loguru import logger
from pipecat.runner.livekit import generate_token, generate_token_with_agent

from config import Config
from core.bot import VoiceBotRunner
from services.integration import IntegrationService
from services.voice_agent import VoiceAgentService

router = APIRouter()
voice_agent_service = VoiceAgentService()
integration_service = IntegrationService()
runner = VoiceBotRunner()


# Dictionary to track bot processes: {pid: (process, room_name)}
bot_procs: dict[int, tuple[subprocess.Popen, str]] = {}


def cleanup():
    """Cleanup function to terminate all bot processes.

    Called during server shutdown.
    """
    for entry in bot_procs.values():
        proc = entry[0]
        proc.terminate()
        proc.wait()


async def reap_process(proc: subprocess.Popen, pid: int):
    loop = asyncio.get_running_loop()

    # wait() in executor so it doesn't block event loop
    await loop.run_in_executor(None, proc.wait)

    # cleanup
    bot_procs.pop(pid, None)
    logger.info(f"Reaped subprocess PID {pid}")


@router.get("/webrtc/api/offer")
async def offer(
    voice_agent_id: str | None = None,
):
    if not voice_agent_id:
        return

    voice_agent = await voice_agent_service.getById(id=voice_agent_id)
    if not voice_agent:
        return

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

    bot_file = "main_local_agent"

    try:
        env = os.environ.copy()
        env.update(
            {
                "LIVEKIT_ROOM_NAME": room_name,
                "LIVEKIT_URL": room_url,
                "LIVEKIT_TOKEN": agent_token,
                "VOICE_AGENT_ID": voice_agent_id,
            }
        )
        proc = subprocess.Popen(
            [f"python3 -m {bot_file}"],
            shell=True,
            bufsize=1,
            # cwd=os.path.dirname(os.path.abspath(__file__)),
            env=env,
        )
        asyncio.create_task(reap_process(proc, proc.pid))
        bot_procs[proc.pid] = (proc, room_name)

    except Exception as e:
        logger.exception("error while starting process", e)
        raise HTTPException(status_code=500, detail=f"Failed to start subprocess: {e}")

    return {
        "room": room_name,
        "token": user_token,
        "url": Config.LIVEKIT_URL,
    }
