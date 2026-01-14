import base64
from contextlib import asynccontextmanager

import newrelic
import pystache
from loguru import logger
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.trace import Status, StatusCode
from pipecat.adapters.schemas.tools_schema import ToolsSchema
from pipecat.audio.mixers.soundfile_mixer import SoundfileMixer
from pipecat.audio.turn.smart_turn.local_smart_turn_v3 import LocalSmartTurnAnalyzerV3
from pipecat.audio.vad.silero import SileroVADAnalyzer, VADParams
from pipecat.frames.frames import LLMRunFrame, LLMTextFrame, TTSSpeakFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair
from pipecat.processors.filters.stt_mute_filter import STTMuteConfig, STTMuteFilter, STTMuteStrategy
from pipecat.processors.frameworks.rtvi import RTVIObserver, RTVIProcessor
from pipecat.processors.transcript_processor import TranscriptProcessor
from pipecat.runner.types import (
    RunnerArguments,
    SmallWebRTCRunnerArguments,
    WebSocketRunnerArguments,
)
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
from pipecat.utils.tracing.setup import setup_tracing

from config import Config
from db.mongo.voice_agent import VoiceAgent
from db.mongo.voice_agent_tool import VoiceAgentTool
from factory.llm import create_llm_service
from factory.stt import create_stt_service
from factory.tools.factory import create_tools
from factory.tools.types import Tool
from factory.tts import create_tts_service
from factory.types import Integration
from pipecat_extend.frame.conversation import ConversationInfoFrame
from pipecat_extend.observers.usage import UsagesObserver
from pipecat_extend.transports.types import ZeroMqRunnerArguments
from pipecat_extend.transports.zeromq import ZeroMqParams, ZeroMqTransport
from serializers.acefone import AcefoneFrameSerializer


class VoiceBotRunner:
    def __init__(self):
        # NOTE: VAD and Turn analyzers are now created per-call for strong isolation
        # This prevents state leakage between calls on the same worker
        self.setup_tracing()
        self.tracer = trace.get_tracer("pipecat")
        self.turn_analyzer = None
        self.vad_analyzer = None
        self._create_call_analyzers()

    def _create_call_analyzers(self):
        if self.turn_analyzer and self.vad_analyzer:
            return self.turn_analyzer, self.vad_analyzer
        turn_analyzer = LocalSmartTurnAnalyzerV3()
        vad_analyzer = SileroVADAnalyzer(params=VADParams(start_secs=0.2, stop_secs=0.2))
        self.turn_analyzer = turn_analyzer
        self.vad_analyzer = vad_analyzer
        return turn_analyzer, vad_analyzer

    def setup_tracing(self):
        if not Config.LANGFUSE_PUBLIC_KEY or not Config.LANGFUSE_SECRET_KEY:
            logger.info("Langfuse skipped.")
            return

        def patch_trace_input_output():
            from pipecat.utils.tracing import service_decorators

            original_llm = service_decorators.add_llm_span_attributes
            first_call = [True]

            def patched_llm(span, *args, **kwargs):
                original_llm(span, *args, **kwargs)
                # Set the input of the first LLM call as the trace input
                if first_call[0] and kwargs.get("messages") and len(kwargs.get("messages")):
                    span.set_attribute("langfuse.trace.input", kwargs["messages"])
                    first_call[0] = False

                # Set the output of each LLM call as the trace output (last one wins)
                orig_set = span.set_attribute

                def new_set(key, value):
                    orig_set(key, value)
                    if key == "output":
                        orig_set("langfuse.trace.output", value)

                span.set_attribute = new_set

            original_stt = service_decorators.add_stt_span_attributes

            def patched_stt(span, *args, **kwargs):
                original_stt(span, *args, **kwargs)
                if kwargs.get("transcript"):
                    span.set_attribute("output", kwargs.get("transcript"))

            original_tts = service_decorators.add_tts_span_attributes

            def patched_tts(span, *args, **kwargs):
                original_tts(span, *args, **kwargs)
                if kwargs.get("text"):
                    span.set_attribute("input", kwargs.get("text"))

            service_decorators.add_llm_span_attributes = patched_llm
            service_decorators.add_stt_span_attributes = patched_stt
            service_decorators.add_tts_span_attributes = patched_tts

        # Apply patch before tracing setup
        patch_trace_input_output()

        auth_token = base64.b64encode(
            f"{Config.LANGFUSE_PUBLIC_KEY}:{Config.LANGFUSE_SECRET_KEY}".encode("utf-8")
        ).decode("utf-8")

        exporter = OTLPSpanExporter(
            headers={
                "authorization": f"Basic {auth_token}",
            },
        )

        setup_tracing(
            service_name="pipecat",
            exporter=exporter,
            console_export=False,
        )

    def prepare_transport(
        self,
        runner_args: RunnerArguments,
        conversation_frame: ConversationInfoFrame,
        voice_agent: VoiceAgent,
    ):
        transport = None
        audio_in_filter = None

        audio_out_mixer = None

        turn_analyzer, vad_analyzer = self._create_call_analyzers()

        if voice_agent.background_sound > 0:
            audio_out_mixer = SoundfileMixer(
                sound_files={"sound": "audios/output_8k.wav"},
                default_sound="sound",
                volume=voice_agent.background_sound,
            )

        serializer = AcefoneFrameSerializer(
            params=AcefoneFrameSerializer.InputParams(
                call_id=conversation_frame.id,
                stream_sid=conversation_frame.stream_id,
                auto_hang_up=True,
            ),
        )

        match runner_args:
            case WebSocketRunnerArguments():
                transport = FastAPIWebsocketTransport(
                    websocket=runner_args.websocket,
                    params=FastAPIWebsocketParams(
                        audio_in_enabled=True,
                        audio_out_enabled=True,
                        serializer=serializer,
                        turn_analyzer=turn_analyzer,
                        vad_analyzer=vad_analyzer,
                        audio_out_mixer=audio_out_mixer,
                        audio_in_filter=audio_in_filter,
                    ),
                )

            case SmallWebRTCRunnerArguments():
                transport = SmallWebRTCTransport(
                    params=TransportParams(
                        audio_in_enabled=True,
                        audio_out_enabled=True,
                        video_in_enabled=False,
                        video_out_enabled=False,
                        turn_analyzer=turn_analyzer,
                        vad_analyzer=vad_analyzer,
                        audio_out_mixer=audio_out_mixer,
                        audio_in_filter=audio_in_filter,
                    ),
                    webrtc_connection=runner_args.webrtc_connection,
                )

            case ZeroMqRunnerArguments():
                transport = ZeroMqTransport(
                    socket=runner_args.socket,
                    params=ZeroMqParams(
                        audio_in_enabled=True,
                        audio_out_enabled=True,
                        serializer=serializer,
                        turn_analyzer=turn_analyzer,
                        vad_analyzer=vad_analyzer,
                        audio_out_mixer=audio_out_mixer,
                        audio_in_filter=audio_in_filter,
                        audio_in_sample_rate=8000,
                        audio_out_sample_rate=8000,
                    ),
                )

        if not transport:
            raise RuntimeError("Invalid Transport")

        return transport

    @asynccontextmanager
    async def bot_observability(self, conversation_id: str):
        with (
            newrelic.agent.BackgroundTask(
                newrelic.agent.application(),
                name=f"call/{conversation_id}",
            ),
            self.tracer.start_as_current_span(
                "bot_session",
                attributes={
                    "langfuse.session.id": conversation_id,
                    "conversation.id": conversation_id,
                },
            ) as span,
        ):
            try:
                yield span
                span.set_status(Status(StatusCode.OK))
            except Exception as exc:
                span.record_exception(exc)
                span.set_status(Status(StatusCode.ERROR))
                raise

    async def run_bot(
        self,
        runner_args: RunnerArguments,
        conversation_frame: ConversationInfoFrame,
        integration: Integration,
    ):
        async with self.bot_observability(conversation_frame.id):
            await self._run_bot(runner_args, conversation_frame, integration)

    async def _run_bot(
        self,
        runner_args: RunnerArguments,
        conversation_frame: ConversationInfoFrame,
        integration: Integration,
    ):
        logger.info("Starting bot")

        agent_config = conversation_frame.voice_agent
        transport = self.prepare_transport(
            runner_args,
            conversation_frame,
            agent_config,
        )

        # Speech-to-Text service
        stt_service = create_stt_service(config=agent_config.stt, integration=integration.stt)

        # Text-to-Speech service
        tts_service = create_tts_service(config=agent_config.tts, integration=integration.tts)

        # LLM service
        llm_service = create_llm_service(config=agent_config.llm, integration=integration.llm)

        def get_task():
            return task

        logger.info(f"STT Service {stt_service}")
        logger.info(f"TTS Service {tts_service}")
        logger.info(f"LLM Service {llm_service}")

        if stt_service is None or tts_service is None or llm_service is None:
            logger.error("Invalid services")
            return False

        # Tools
        user_tools = create_tools(
            get_task=get_task,
            tool_definations=agent_config.tools_definations,
            predefine_func=agent_config.pre_def_func,
            conversation_frame=conversation_frame,
        )

        standard_tools: list[Tool] = []

        for tool in user_tools:
            if tool.execution_context == VoiceAgentTool.ExecutionContext.DURING:
                llm_service.register_function(tool.name, tool.call)
                standard_tools.append(tool)

        tools = ToolsSchema(standard_tools=standard_tools)

        system_prompt = agent_config.llm.system_prompt
        system_prompt = pystache.render(system_prompt, conversation_frame.custom_params)

        messages = [
            {
                "role": "system",
                "content": system_prompt,
            },
        ]

        context = LLMContext(messages=messages, tools=tools)
        context_aggregator = LLMContextAggregatorPair(context)

        transcript = TranscriptProcessor()

        stt_mute_processor = STTMuteFilter(
            config=STTMuteConfig(
                strategies={
                    STTMuteStrategy.MUTE_UNTIL_FIRST_BOT_COMPLETE,
                    # STTMuteStrategy.FUNCTION_CALL,
                }
            ),
        )

        rtvi = RTVIProcessor()

        pipeline = Pipeline(
            [
                transport.input(),
                rtvi,
                stt_service,
                transcript.user(),
                # stt_mute_processor,
                context_aggregator.user(),
                llm_service,
                tts_service,
                transport.output(),
                transcript.assistant(),
                context_aggregator.assistant(),
            ]
        )
        pipelineParams = PipelineParams(
            enable_metrics=True,
            enable_usage_metrics=True,
        )

        if isinstance(transport, ZeroMqTransport):
            pipelineParams.audio_in_sample_rate = 8000
            pipelineParams.audio_out_sample_rate = 8000

        task = PipelineTask(
            pipeline,
            params=pipelineParams,
            observers=[
                RTVIObserver(rtvi),
                UsagesObserver(
                    frame=conversation_frame,
                    llm_context=context,
                    llm_service=llm_service,
                    tools=user_tools,
                ),
            ],
            conversation_id=conversation_frame.id,
            enable_tracing=True,
            enable_turn_tracking=True,
            additional_span_attributes={
                "langfuse.trace.name": "call_" + conversation_frame.id,
                "langfuse.user.id": agent_config.user_id,
                "langfuse.session.id": conversation_frame.id,
            },
        )

        @transport.event_handler("on_client_connected")
        async def on_client_connected(transport, client):
            logger.info("Client connected")
            if agent_config.llm.first_message_mode == "system":
                # Kick off the conversation
                role = "system"
                messages.append({"role": role, "content": "Start the conversation"})
                await task.queue_frames([LLMRunFrame()])
            elif agent_config.llm.first_message_mode == "static":
                message = agent_config.llm.first_message or ""
                messages.append({"role": "assistant", "content": message})
                await task.queue_frames([LLMTextFrame(message), TTSSpeakFrame(message)])

        @transport.event_handler("on_client_disconnected")
        async def on_client_disconnected(transport, client):
            logger.info("Client disconnected")
            await task.cancel()

        @transcript.event_handler("on_transcript_update")
        async def handle_update(processor, frame):
            for message in frame.messages:
                # logger.info(f"{message.role}: {message.content}")
                pass

        runner = PipelineRunner(handle_sigint=False)

        await task.queue_frame(conversation_frame)
        await runner.run(task)
        return True
