from langchain_core.messages import AIMessageChunk, ToolMessage
from loguru import logger
from pipecat.adapters.services.gemini_adapter import GeminiLLMInvocationParams
from pipecat.frames.frames import (
    Frame,
    LLMContextFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMUpdateSettingsFrame,
)
from pipecat.metrics.metrics import LLMTokenUsage
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.openai_llm_context import (
    OpenAILLMContext,
)
from pipecat.processors.frame_processor import FrameDirection
from pipecat.services.llm_service import LLMService
from pipecat.utils.tracing.service_decorators import traced_llm

from factory.langchain import get_agent
from factory.llm import gemini_llm


class GoogleLLMService(LLMService):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self._agent = get_agent(system_prompt="You are a bot", config=gemini_llm, get_task=None)
        # Initialize the API client. Subclasses can override this if needed.
        self.create_client()

    def can_generate_metrics(self) -> bool:
        """Check if the service can generate usage metrics.

        Returns:
            True, as Google AI provides token usage metrics.
        """
        return True

    def create_client(self):
        pass

    async def _stream_content(self, params_from_context: GeminiLLMInvocationParams):
        await self.start_ttfb_metrics()
        response = await self._agent.ainvoke("qwertyuiop")
        return response

    @traced_llm
    async def _process_context(self, context: OpenAILLMContext | LLMContext):
        await self.push_frame(LLMFullResponseStartFrame())

        prompt_tokens = 0
        completion_tokens = 0
        total_tokens = 0
        cache_read_input_tokens = 0
        reasoning_tokens = 0


        try:
            # Generate content using either OpenAILLMContext or universal LLMContext
            response = await self._stream_content(context)

            function_calls: list[ToolMessage] = []
            async for chunk in response:
                # Stop TTFB metrics after the first chunk
                await self.stop_ttfb_metrics()
                # Gemini may send usage_metadata in multiple chunks with varying behavior:
                # - Sometimes a single chunk, sometimes multiple chunks
                # - Token counts may be cumulative (growing) or may change between chunks
                # - Early chunks may include estimates/overhead that gets refined
                # We use assignment (not accumulation) because the final chunk always contains
                # the authoritative, billable token usage for the entire response.

                chunk = chunk[0]

                if isinstance(chunk, AIMessageChunk) and chunk.usage_metadata:
                    prompt_tokens = chunk.usage_metadata.get("input_tokens") or 0
                    completion_tokens = chunk.usage_metadata.get("output_tokens") or 0
                    total_tokens = chunk.usage_metadata.get("total_tokens", 0) or 0
                    cache_read_input_tokens = 0
                    reasoning_tokens = chunk.usage_metadata.get("output_token_details").get(
                        "reasoning"
                    )

                if isinstance(chunk, ToolMessage):
                    pass

            await self.run_function_calls(function_calls)
        except Exception as e:
            logger.exception(f"{self} exception: {e}")
        finally:
            await self.start_llm_usage_metrics(
                LLMTokenUsage(
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    cache_read_input_tokens=cache_read_input_tokens,
                    reasoning_tokens=reasoning_tokens,
                )
            )
            await self.push_frame(LLMFullResponseEndFrame())

    async def run_function_calls():
        pass

    async def process_frame(self, frame: Frame, direction: FrameDirection):
        """Process incoming frames and handle different frame types.

        Args:
            frame: The frame to process.
            direction: Direction of frame processing.
        """
        await super().process_frame(frame, direction)

        context = None

        if isinstance(frame, LLMContextFrame):
            # Handle universal (LLM-agnostic) LLM context frames
            context = frame.context
        elif isinstance(frame, LLMUpdateSettingsFrame):
            await self._update_settings(frame.settings)
        else:
            await self.push_frame(frame, direction)

        if context:
            await self._process_context(context)

    async def stop(self, frame):
        """Override stop to gracefully close the client."""
        await super().stop(frame)
        await self._close_client()

    async def cancel(self, frame):
        """Override cancel to gracefully close the client."""
        await super().cancel(frame)
        await self._close_client()

    async def _close_client(self):
        pass

    def create_context_aggregator(self):
        pass
