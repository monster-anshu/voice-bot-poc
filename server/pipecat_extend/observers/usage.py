import time

from pipecat.frames.frames import EndFrame, MetricsFrame, StartFrame
from pipecat.metrics.metrics import (
    LLMTokenUsage,
    LLMUsageMetricsData,
    MetricsData,
    TTSUsageMetricsData,
)
from pipecat.observers.base_observer import BaseObserver, FramePushed

from pipecat_extend.frame.conversation import ConversationInfoFrame


class STTUsageMetricsData(MetricsData):
    """Speech-to-Text usage metrics data."""

    start: float
    end: float
    duration: float


class UsagesObserver(BaseObserver):
    def __init__(
        self,
        *,
        name=None,
        frame: ConversationInfoFrame,
        **kwargs,
    ):
        super().__init__(name=name, **kwargs)
        self.llm_tokens = LLMUsageMetricsData(
            processor=frame.voice_agent.llm.provider,
            model=frame.voice_agent.llm.provider,
            value=LLMTokenUsage(
                cache_creation_input_tokens=0,
                cache_read_input_tokens=0,
                completion_tokens=0,
                prompt_tokens=0,
                reasoning_tokens=0,
                total_tokens=0,
            ),
        )
        self.tts_tokens = TTSUsageMetricsData(
            value=0,
            processor=frame.voice_agent.tts.provider,
            model=frame.voice_agent.tts.provider,
        )
        self.stt_tokens = STTUsageMetricsData(
            processor=frame.voice_agent.tts.provider,
            model=frame.voice_agent.tts.provider,
            duration=0,
            end=0,
            start=0,
        )
        self._is_end = False

    async def on_push_frame(self, data: FramePushed):
        src = data.source
        dst = data.destination
        frame = data.frame
        direction = data.direction
        timestamp = data.timestamp

        if isinstance(frame, ConversationInfoFrame):
            self._conversation_id = frame._conversation_id
            self._voice_agent = frame._voice_agent
            return

        if isinstance(frame, EndFrame) and not self._is_end:
            self._is_end = True
            
            self.stt_tokens.end = time.time()
            self.stt_tokens.duration = round(self.stt_tokens.end - self.stt_tokens.start, 2)

            print("TTS usages : ", self.tts_tokens.__dict__)
            print("LLM usages : ", self.llm_tokens.__dict__)
            print("STT Duration : ", self.stt_tokens.__dict__)
            print("STT Duration : ", self.stt_tokens.duration)
            return

        if isinstance(frame, StartFrame) and not self.stt_tokens.start:
            self.stt_tokens.start = time.time()
            return

        if not isinstance(frame, MetricsFrame):
            return

        for usage in frame.data:
            self.sum_usages(usage)

    def sum_usages(self, usage: MetricsData):
        if isinstance(usage, LLMUsageMetricsData):
            token_tracker = self.llm_tokens.value
            token_usages = usage.value
            token_tracker.prompt_tokens += token_usages.prompt_tokens or 0
            token_tracker.completion_tokens += token_usages.completion_tokens or 0
            token_tracker.total_tokens += token_usages.total_tokens or 0
            token_tracker.cache_read_input_tokens += token_usages.cache_read_input_tokens or 0
            token_tracker.reasoning_tokens += token_usages.reasoning_tokens or 0
            token_tracker.cache_creation_input_tokens += (
                token_usages.cache_creation_input_tokens or 0
            )

        if isinstance(usage, TTSUsageMetricsData):
            self.tts_tokens.value += usage.value
