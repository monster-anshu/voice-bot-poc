from typing import Any

from beanie import Document
from pipecat.metrics.metrics import LLMTokenUsage


class VoiceAgentStructuredOutput(Document):
    u_id: int
    c_id: str
    output: dict
    used_token: LLMTokenUsage

    class Settings:
        name = "voice_agent_structured_output"
