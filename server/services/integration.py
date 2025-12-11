import asyncio
from typing import Literal

from config import Config
from db.mongo.default_integrations import DefaultIntegration
from db.mongo.voice_agent import VoiceAgent
from factory.tools.static_tools import SYSTEM_PROMPT
from factory.types import Integration
from utils.encryption import decryptor


class IntegrationService:
    async def _get_single_cred(
        self,
        provider: str,
        type: Literal["llm", "tts", "stt"],
    ):
        integration = await DefaultIntegration.find_one(
            DefaultIntegration.provider == provider, DefaultIntegration.type == type
        )

        if not integration:
            return None

        integration.api_key = decryptor.decrypt(integration.api_key)

        return integration

    async def get_credentials(self, voice_agent: VoiceAgent) -> Integration:
        # Extract providers from the voice agent
        provider_map = {
            "llm": voice_agent.llm.provider,
            "tts": voice_agent.tts.provider,
            "stt": voice_agent.stt.provider,
        }

        # Fetch all credentials concurrently
        llm, tts, stt = await asyncio.gather(
            self._get_single_cred(provider_map["llm"], "llm"),
            self._get_single_cred(provider_map["tts"], "tts"),
            self._get_single_cred(provider_map["stt"], "stt"),
        )

        return Integration(llm=llm, tts=tts, stt=stt)

    async def get_static_integration(self):
        murf_tts = VoiceAgent.TTSConfig(
            provider="murf",
            model="FALCON",
            voice_id="Zion",
        )

        sarvam_tts = VoiceAgent.TTSConfig(
            provider="sarvam",
            model="bulbul:v2",
            voice_id="hitesh",
        )

        gemini_llm = VoiceAgent.LLMConfig(
            provider="google",
            model="gemini-2.0-flash",
        )

        openai_llm = VoiceAgent.LLMConfig(
            provider="openai",
            model="gpt-4o-mini",
        )

        openrouter_llm = VoiceAgent.LLMConfig(
            provider="openrouter",
            model="amazon/nova-2-lite-v1:free",
        )

        sarvam_stt = VoiceAgent.STTConfig(
            provider="sarvam",
            model="saarika:v2.5",
        )

        elevenlabs_stt = VoiceAgent.STTConfig(
            provider="elevenlabs",
            model="scribe_v2_realtime",
        )

        voice_agent = VoiceAgent(
            tools=[],
            stt=elevenlabs_stt,
            llm=openai_llm,
            tts=murf_tts,
            pre_def_func=VoiceAgent.PreDefinedFunctionConfig(end_call=True),
            user_id=4663,
        )

        voice_agent.llm.system_prompt = SYSTEM_PROMPT

        # Map configs
        provider_map = {
            "llm": voice_agent.llm.provider,
            "tts": voice_agent.tts.provider,
            "stt": voice_agent.stt.provider,
        }

        # ---------------------------
        # Static credentials for local testing
        # ---------------------------
        static_creds = {
            ("google", "llm"): DefaultIntegration(
                provider="google",
                type="llm",
                api_key=Config.GOOGLE_API_KEY,
            ),
            ("openai", "llm"): DefaultIntegration(
                provider="openai",
                type="llm",
                api_key=Config.OPEN_AI_KEY,
            ),
            ("openrouter", "llm"): DefaultIntegration(
                provider="openrouter",
                type="llm",
                api_key=Config.OPEN_ROUTER_API_KEY,
            ),
            ("sarvam", "tts"): DefaultIntegration(
                provider="sarvam",
                type="tts",
                api_key=Config.SARVAM_API_KEY,
            ),
            ("murf", "tts"): DefaultIntegration(
                provider="murf",
                type="tts",
                api_key=Config.MURF_API_KEY,
                api_url="wss://in.api.murf.ai/v1/speech/stream-input",
            ),
            ("sarvam", "stt"): DefaultIntegration(
                provider="sarvam",
                type="stt",
                api_key=Config.SARVAM_API_KEY,
            ),
            ("elevenlabs", "stt"): DefaultIntegration(
                provider="elevenlabs",
                type="stt",
                api_key=Config.ELEVENLABS_API_KEY,
            ),
        }

        def pick(provider: str, type_: str):
            return static_creds.get((provider, type_))

        llm_key = pick(provider_map["llm"], "llm")
        tts_key = pick(provider_map["tts"], "tts")
        stt_key = pick(provider_map["stt"], "stt")

        # ---------------------------
        # Return Integration object
        # ---------------------------
        integration = Integration(
            llm=llm_key,
            tts=tts_key,
            stt=stt_key,
        )

        return voice_agent, integration
