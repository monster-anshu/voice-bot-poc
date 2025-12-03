from pipecat.services.deepgram.tts import DeepgramTTSService
from pipecat.services.sarvam.tts import SarvamTTSService
from pipecat.services.tts_service import TTSService

from config import Config
from db.mongo.voice_agent import VoiceAgent
from pipecat_extend.services.murf.tts import MurfTTSService


def create_tts_service(config: VoiceAgent.TTSConfig):
    tts_service: TTSService | None = None

    if config.provider == "sarvam":
        tts_service = SarvamTTSService(
            api_key=Config.SARVAM_API_KEY,
            model=config.model,
            voice_id=config.voice_id,
            params=SarvamTTSService.InputParams(),
        )

    if config.provider == "deepgram":
        tts_service = DeepgramTTSService(
            api_key=Config.DEEPGRAM_API_KEY,
            model=config.model,
            voice=config.voice_id,
        )

    if config.provider == "murf":
        tts_service = MurfTTSService(
            api_key=Config.MURF_API_KEY,
            # url="wss://in.api.murf.ai/v1/speech/stream",
            url="wss://in.api.murf.ai/v1/speech/stream-input",
            params=MurfTTSService.InputParams(
                voice_id=config.voice_id,
                model=config.model,
                style="Conversational",
            ),
        )

    return tts_service
