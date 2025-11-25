from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.sarvam.stt import SarvamSTTService
from pipecat.services.stt_service import STTService

from config import Config
from factory.types import STTConfig

# Instantiate configs
sarvam_sst = STTConfig(
    provider="SARVAM",
    model="saarika:v2.5",
    api_key=Config.SARVAM_API_KEY,
)

deepgram_sst = STTConfig(
    provider="DEEPGRAM",
    model="nova-3",
    api_key=Config.DEEPGRAM_API_KEY,
)


def create_stt_service(config: STTConfig):
    stt_service: STTService | None = None

    if config.provider == "SARVAM":
        stt_service = SarvamSTTService(
            api_key=config.api_key,
            model=config.model,
        )

    if config.provider == "DEEPGRAM":
        stt_service = DeepgramSTTService(
            api_key=config.api_key,
            model=config.model,
        )

    return stt_service
