from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.sarvam.stt import SarvamSTTService
from pipecat.services.stt_service import STTService
from pipecat.services.elevenlabs.stt import ElevenLabsRealtimeSTTService
from config import Config
from db.mongo.voice_agent import STTConfig

# Instantiate configs
# sarvam_sst = STTConfig(
#     provider="sarvam",
#     model="saarika:v2.5",
#     api_key=Config.SARVAM_API_KEY,
# )

# deepgram_sst = STTConfig(
#     provider="deepgram",
#     model="nova-3",
#     api_key=Config.DEEPGRAM_API_KEY,
# )


def create_stt_service(config: STTConfig):
    stt_service: STTService | None = None

    if config.provider == "sarvam":
        stt_service = SarvamSTTService(
            api_key=Config.SARVAM_API_KEY, model=config.model, params=SarvamSTTService.InputParams()
        )

    if config.provider == "deepgram":
        stt_service = DeepgramSTTService(
            api_key=Config.DEEPGRAM_API_KEY,
            model=config.model,
        )

    if config.provider == "elevenlabs":
        stt_service = ElevenLabsRealtimeSTTService(
            api_key=Config.ELEVENLABS_API_KEY,
            model=config.model,
        )
        
    return stt_service
