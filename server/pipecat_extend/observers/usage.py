import asyncio
import json
import time

import jsonata
import pystache
from loguru import logger
from pipecat.frames.frames import CancelFrame, EndFrame, MetricsFrame, StartFrame, StopFrame
from pipecat.metrics.metrics import (
    LLMTokenUsage,
    LLMUsageMetricsData,
    MetricsData,
    TTSUsageMetricsData,
)
from pipecat.observers.base_observer import BaseObserver, FramePushed
from pipecat.pipeline.pipeline import Pipeline
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.services.llm_service import FunctionCallParams, FunctionCallResultCallback, LLMService
from pipecat.services.tts_service import TTSService

from db.mongo.token_usages import TokenUsages
from db.mongo.voice_agent_flow import VoiceAgentFlow
from db.mongo.voice_agent_structured_output import VoiceAgentStructuredOutput
from db.mongo.voice_agent_tool import VoiceAgentTool
from factory.tools.api_tool import ApiTool
from factory.tools.types import Tool
from pipecat_extend.frame.context import StructureContextUpdateFrame
from pipecat_extend.frame.conversation import ConversationInfoFrame
from utils.transcript import messages_to_transcript

from .metrics import STTUsageMetricsData
from .strctured_data import StucturedDataExractor


class PostCallHandler(FunctionCallResultCallback):
    async def __call__(self, result, *, properties=None):
        await super().__call__(result, properties=properties)


class UsagesObserver(BaseObserver):
    def __init__(
        self,
        *,
        name=None,
        frame: ConversationInfoFrame,
        llm_context: LLMContext,
        llm_service: LLMService,
        tools: list[Tool],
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
        self._llm_service = llm_service
        self._conversation = frame
        self._tools = tools
        self._structuredOutput: VoiceAgentStructuredOutput | None = None

    async def extract_data(self):
        messages = self._llm_context.get_messages()
        transcript = messages_to_transcript(messages=messages)

        if (
            not self._voice_agent.structured_data
            or not self._voice_agent.structured_data.enabled
            or not self._voice_agent.structured_data.prompt.strip()
        ):
            return

        data_extractor = StucturedDataExractor(self._llm_service)

        system_prompt = self._voice_agent.structured_data.prompt
        system_prompt = pystache.render(system_prompt, self._conversation.custom_params)

        context = LLMContext(messages=[])
        context.messages.append({"role": "system", "content": system_prompt})
        context.messages.append({"role": "user", "content": transcript})

        schema = self._voice_agent.structured_data.ds_schema
        result = await data_extractor.run_inference(context, schema)

        if not result:
            return

        value, token_usages = result
        token_tracker = self.llm_tokens.value
        token_tracker.prompt_tokens += token_usages.prompt_tokens or 0
        token_tracker.completion_tokens += token_usages.completion_tokens or 0
        token_tracker.total_tokens += token_usages.total_tokens or 0
        token_tracker.cache_read_input_tokens += token_usages.cache_read_input_tokens or 0
        token_tracker.reasoning_tokens += token_usages.reasoning_tokens or 0
        token_tracker.cache_creation_input_tokens += token_usages.cache_creation_input_tokens or 0

        structuredOutput = VoiceAgentStructuredOutput(
            c_id=self._conversation.id,
            u_id=self._conversation.user_id,
            output=value,
            used_token=token_usages,
        )

        await structuredOutput.insert()
        self._structuredOutput = structuredOutput

    async def handle_stop(self):
        self.stt_tokens.end = time.time()
        self.stt_tokens.duration = round(self.stt_tokens.end - self.stt_tokens.start, 2)

        logger.info(f"TTS usages : {self.tts_tokens.__dict__}")
        logger.info(f"LLM usages : {self.llm_tokens.__dict__}")
        logger.info(f"STT Duration : {self.stt_tokens.__dict__}")

        messages = self._llm_context.get_messages()
        voice_agent_flow = VoiceAgentFlow(
            llm_context=messages,
            c_id=self._conversation.id,
            u_id=self._conversation.user_id,
        )
        await self.extract_data()
        await self.usages.insert()
        await voice_agent_flow.insert()
        await self._execute_end_tools()
        logger.info("Transcript saved")

    async def update_context(self, frame: StructureContextUpdateFrame):
        print(frame.__dict__)

    async def on_push_frame(self, data: FramePushed):
        src = data.source
        dst = data.destination
        frame = data.frame
        direction = data.direction
        timestamp = data.timestamp

        match frame:
            case ConversationInfoFrame():
                self._voice_agent = frame.voice_agent

            case EndFrame() | CancelFrame() | StopFrame() if not self._is_end:
                self._is_end = True
                asyncio.create_task(self.handle_stop())

            case StartFrame() if not self.stt_tokens.start:
                self.stt_tokens.start = time.time()

            case StructureContextUpdateFrame() if isinstance(src, Pipeline):
                await self.update_context(frame)

            case MetricsFrame():
                for usage in frame.data:
                    self.sum_usages(usage, data)

    def sum_usages(self, usage: MetricsData, data: FramePushed):
        match usage:
            case LLMUsageMetricsData() if isinstance(data.source, LLMService):
                token_usages = usage.value
                token_tracker = self.llm_tokens.value
                token_tracker.prompt_tokens += token_usages.prompt_tokens or 0
                token_tracker.completion_tokens += token_usages.completion_tokens or 0
                token_tracker.total_tokens += token_usages.total_tokens or 0
                token_tracker.cache_read_input_tokens += token_usages.cache_read_input_tokens or 0
                token_tracker.reasoning_tokens += token_usages.reasoning_tokens or 0
                token_tracker.cache_creation_input_tokens += (
                    token_usages.cache_creation_input_tokens or 0
                )

            case TTSUsageMetricsData() if isinstance(data.source, TTSService):
                self.tts_tokens.value += usage.value

    async def _execute_end_tools(self):
        # Filter POST tools early
        post_tools = [
            tool
            for tool in self._tools
            if tool.execution_context == VoiceAgentTool.ExecutionContext.POST
        ]

        if not post_tools:
            return

        # Build base context once
        base_context = dict(self._conversation.custom_params)

        if self._structuredOutput:
            base_context["structured_output"] = self._structuredOutput.output

        async def run_tool(tool):
            try:
                expr = jsonata.Jsonata(tool._agent_tool.request_json)
                args = expr.evaluate(base_context)

                params = FunctionCallParams(
                    tool_call_id=tool.name,
                    function_name=tool.name,
                    arguments=args,
                    context=LLMContext(),
                    result_callback=PostCallHandler(),
                    llm=None,
                )

                await tool.call(params)

            except asyncio.CancelledError:
                raise  # important: don't swallow cancellations
            except Exception as e:
                logger.exception(
                    "Post tool execution failed",
                    extra={
                        "tool": tool.name,
                        "error": str(e),
                    },
                )

        # Run all tools concurrently
        await asyncio.gather(
            *(run_tool(tool) for tool in post_tools),
            return_exceptions=False,  # errors handled inside
        )
