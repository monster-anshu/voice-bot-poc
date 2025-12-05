from beanie import Document
from pipecat.metrics.metrics import (
    LLMUsageMetricsData,
    TTSUsageMetricsData,
)

from pipecat_extend.observers.metrics import STTUsageMetricsData


class TokenUsages(Document):
    llm: LLMUsageMetricsData
    tts: TTSUsageMetricsData
    stt: STTUsageMetricsData
    c_id: str
    u_id: int

    class Settings:
        name = "voice_agents_usages"
