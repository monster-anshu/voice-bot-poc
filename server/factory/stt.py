from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.elevenlabs.stt import CommitStrategy, ElevenLabsRealtimeSTTService
from pipecat.services.sarvam.stt import SarvamSTTService
from pipecat.services.stt_service import STTService

from config import Config
from db.mongo.default_integrations import DefaultIntegration
from db.mongo.voice_agent import VoiceAgent


def create_stt_service(config: VoiceAgent.STTConfig, integration: DefaultIntegration):
    stt_service: STTService | None = None

    if config.provider == "sarvam":
        stt_service = SarvamSTTService(
            api_key=integration.api_key,
            model=config.model,
            params=SarvamSTTService.InputParams(
                high_vad_sensitivity=True,
            ),
        )

    if config.provider == "deepgram":
        stt_service = DeepgramSTTService(
            api_key=integration.api_key,
            model=config.model,
        )

    if config.provider == "elevenlabs":
        stt_service = ElevenLabsRealtimeSTTService(
            api_key=integration.api_key,
            model=config.model,
            params=ElevenLabsRealtimeSTTService.InputParams(
                vad_threshold=0.1,
                commit_strategy=CommitStrategy.MANUAL,
                min_speech_duration_ms=50,
                min_silence_duration_ms=50,
            ),
        )

    # stt_service = SarvamSTTService(
    #     api_key=Config.SARVAM_API_KEY,
    #     model="saarika:v2.5",
    #     params=SarvamSTTService.InputParams(
    #         high_vad_sensitivity=True,
    #     ),
    # )

    return stt_service
