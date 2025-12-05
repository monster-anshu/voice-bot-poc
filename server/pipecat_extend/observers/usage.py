import time

from loguru import logger
from pipecat.frames.frames import CancelFrame, EndFrame, MetricsFrame, StartFrame, StopFrame
from pipecat.metrics.metrics import (
    LLMTokenUsage,
    LLMUsageMetricsData,
    MetricsData,
    TTSUsageMetricsData,
)
from pipecat.observers.base_observer import BaseObserver, FramePushed
from pipecat.processors.aggregators.llm_context import LLMContext

from db.mongo.token_usages import TokenUsages
from db.mongo.voice_agent_flow import VoiceAgentFlow
from factory.tools.factory import GetTaskType
from pipecat_extend.frame.conversation import ConversationInfoFrame

from .metrics import STTUsageMetricsData


class UsagesObserver(BaseObserver):
    def __init__(
        self,
        *,
        name=None,
        frame: ConversationInfoFrame,
        llm_context: LLMContext,
        **kwargs,
    ):
        super().__init__(name=name, **kwargs)
        self.llm_tokens = LLMUsageMetricsData(
            processor=frame.voice_agent.llm.provider,
            model=frame.voice_agent.llm.model,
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
            model=frame.voice_agent.tts.model,
        )
        self.stt_tokens = STTUsageMetricsData(
            processor=frame.voice_agent.stt.provider,
            model=frame.voice_agent.stt.model,
            duration=0,
            end=0,
            start=0,
        )

        self.usages = TokenUsages(
            c_id=frame.id,
            u_id=frame.user_id,
            llm=self.llm_tokens,
            stt=self.stt_tokens,
            tts=self.tts_tokens,
        )
        self._is_end = False
        self._llm_context = llm_context
        self._conversation = frame

    async def handle_stop(self):
        self._is_end = True

        self.stt_tokens.end = time.time()
        self.stt_tokens.duration = round(self.stt_tokens.end - self.stt_tokens.start, 2)

        logger.debug(f"TTS usages : {self.tts_tokens.__dict__}")
        logger.debug(f"LLM usages : {self.llm_tokens.__dict__}")
        logger.debug(f"STT Duration : {self.stt_tokens.__dict__}")
        messages = self._llm_context.get_messages()
        voice_agent_flow = VoiceAgentFlow(
            llm_context=messages,
            c_id=self._conversation.id,
            u_id=self._conversation.user_id,
        )
        await voice_agent_flow.insert()
        await self.usages.insert()

    async def on_push_frame(self, data: FramePushed):
        src = data.source
        dst = data.destination
        frame = data.frame
        direction = data.direction
        timestamp = data.timestamp

        if isinstance(frame, ConversationInfoFrame):
            self._voice_agent = frame.voice_agent
            return

        if (
            isinstance(frame, EndFrame)
            or isinstance(frame, CancelFrame)
            or isinstance(frame, StopFrame)
        ) and not self._is_end:
            await self.handle_stop()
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
