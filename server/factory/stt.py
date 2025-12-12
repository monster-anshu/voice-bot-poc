from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.elevenlabs.stt import ElevenLabsRealtimeSTTService
from pipecat.services.sarvam.stt import SarvamSTTService
from pipecat.services.stt_service import STTService

from db.mongo.default_integrations import DefaultIntegration
from db.mongo.voice_agent import VoiceAgent


def create_stt_service(config: VoiceAgent.STTConfig, integration: DefaultIntegration):
    stt_service: STTService | None = None

    if config.provider == "sarvam":
        stt_service = SarvamSTTService(
            api_key=integration.api_key,
            model=config.model,
            params=SarvamSTTService.InputParams(),
        )

    if config.provider == "deepgram":
        stt_service = DeepgramSTTService(
            api_key=integration.api_key,
            model=config.model,
        )

    if config.provider == "elevenlabs":
        print(config)
        print(integration)
        stt_service = ElevenLabsRealtimeSTTService(
            api_key=integration.api_key,
            model=config.model,
            params=ElevenLabsRealtimeSTTService.InputParams(),
        )

    return stt_service
