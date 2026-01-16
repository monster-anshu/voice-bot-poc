from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.services.deepgram.tts import DeepgramTTSService
from pipecat.services.elevenlabs.tts import ElevenLabsTTSService
from pipecat.services.sarvam.tts import SarvamTTSService
from pipecat.services.tts_service import TTSService

from db.mongo.default_integrations import DefaultIntegration
from db.mongo.voice_agent import VoiceAgent
from pipecat_extend.services.murf.tts import MurfTTSService


def create_tts_service(config: VoiceAgent.TTSConfig, integration: DefaultIntegration):
    tts_service: TTSService | None = None

    if config.provider == "cartesia":
        tts_service = CartesiaTTSService(
            api_key=integration.api_key,
            model=config.model,
            voice_id=config.voice_id,
            params=CartesiaTTSService.InputParams(),
        )

    if config.provider == "sarvam":
        tts_service = SarvamTTSService(
            api_key=integration.api_key,
            model=config.model,
            voice_id=config.voice_id,
            params=SarvamTTSService.InputParams(),
        )

    if config.provider == "deepgram":
        tts_service = DeepgramTTSService(
            api_key=integration.api_key,
            model=config.model,
            voice=config.voice_id,
        )

    if config.provider == "elevenlabs":
        tts_service = ElevenLabsTTSService(
            api_key=integration.api_key,
            model=config.model,
            voice=config.voice_id,
        )

    if config.provider == "murf":
        tts_service = MurfTTSService(
            api_key=integration.api_key,
            url=integration.api_url,
            params=MurfTTSService.InputParams(
                voice_id=config.voice_id,
                model=config.model,
                style="Conversational",
            ),
        )

    if config.provider == "elevenlabs":
        tts_service = ElevenLabsTTSService(
            api_key=integration.api_key,
            voice_id=config.voice_id,
            model=config.model,
        )

    return tts_service
