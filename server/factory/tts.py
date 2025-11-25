from pipecat.services.deepgram.tts import DeepgramTTSService
from pipecat.services.sarvam.tts import SarvamTTSService
from pipecat.services.tts_service import TTSService

from config import Config
from factory.types import TTSConfig

sarvam_tts = TTSConfig(
    provider="SARVAM",
    model="bulbul:v2",
    voice_id="hitesh",
    api_key=Config.SARVAM_API_KEY,
)

deepgram_tts = TTSConfig(
    provider="DEEPGRAM",
    model="NA",
    voice_id=Config.DEEPGRAM_VOICE_ID,
    api_key=Config.DEEPGRAM_API_KEY,
)


def create_tts_service(config: TTSConfig):
    tts_service: TTSService | None = None

    if config.provider == "SARVAM":
        tts_service = SarvamTTSService(
            api_key=config.api_key,
            model=config.model,
            voice_id=config.voice_id,
        )

    if config.provider == "DEEPGRAM":
        tts_service = DeepgramTTSService(
            api_key=config.api_key,
            model=config.model,
            voice=config.voice_id,
        )

    return tts_service
