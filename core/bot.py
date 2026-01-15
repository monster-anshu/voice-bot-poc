import asyncio
import base64
import json
from contextlib import asynccontextmanager, nullcontext

import aiohttp
import newrelic
import pystache
from loguru import logger
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.trace import Status, StatusCode
from pipecat.adapters.schemas.tools_schema import ToolsSchema
from pipecat.audio.filters.rnnoise_filter import RNNoiseFilter
from pipecat.audio.mixers.soundfile_mixer import SoundfileMixer
from pipecat.audio.turn.smart_turn.local_smart_turn_v3 import LocalSmartTurnAnalyzerV3
from pipecat.audio.vad.silero import SileroVADAnalyzer, VADParams
from pipecat.frames.frames import LLMRunFrame, LLMTextFrame, TTSSpeakFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.frameworks.rtvi import RTVIMessage, RTVIObserver, RTVIProcessor
from pipecat.runner.types import (
    RunnerArguments,
    SmallWebRTCRunnerArguments,
    WebSocketRunnerArguments,
)
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.livekit.transport import LiveKitParams, LiveKitTransport
from pipecat.transports.livekit.utils import LiveKitRESTHelper
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
from pipecat.turns.user_stop import TurnAnalyzerUserTurnStopStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies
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
from pipecat_extend.transports.types import LiveKitRunnerArguments, ZeroMqRunnerArguments
from pipecat_extend.transports.zeromq import ZeroMqParams, ZeroMqTransport
from serializers.acefone import AcefoneFrameSerializer


class VoiceBotRunner:
    def __init__(self):
        self.setup_tracing()
        self.tracer = trace.get_tracer("pipecat")
        self.strategy = TurnAnalyzerUserTurnStopStrategy(turn_analyzer=LocalSmartTurnAnalyzerV3())
        self.vad_analyzer = SileroVADAnalyzer(
            params=VADParams(
                start_secs=0.2,
                stop_secs=0.2,
            )
        )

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
        # audio_in_filter = RNNoiseFilter()
        audio_in_filter = None
        audio_out_mixer = None

        vad_analyzer = self.vad_analyzer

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
                        vad_analyzer=vad_analyzer,
                        audio_out_mixer=audio_out_mixer,
                        audio_in_filter=audio_in_filter,
                        audio_in_sample_rate=8000,
                        audio_out_sample_rate=8000,
                    ),
                )
            case LiveKitRunnerArguments():
                transport = LiveKitTransport(
                    params=LiveKitParams(
                        audio_in_enabled=True,
                        audio_out_enabled=True,
                        video_in_enabled=False,
                        video_out_enabled=False,
                        vad_analyzer=vad_analyzer,
                        audio_out_mixer=audio_out_mixer,
                        audio_in_filter=audio_in_filter,
                    ),
                    room_name=runner_args.room_name,
                    token=runner_args.token,
                    url=runner_args.url,
                )

        if not transport:
            raise RuntimeError("Invalid Transport")

        return transport

    @asynccontextmanager
    async def bot_observability(self, conversation: ConversationInfoFrame):
        newrelic_ctx = (
            newrelic.agent.BackgroundTask(
                newrelic.agent.application(),
                name=f"call/{conversation.id}",
            )
            if Config.NEW_RELIC_AGENT_ENABLED
            else nullcontext()
        )

        trace_attributes = dict()
        trace_attributes["call_type"] = conversation.call_type
        trace_attributes["customer_number"] = conversation.custom_params.get("customer_number")

        if conversation.voice_agent.id:
            trace_attributes["agent_id"] = str(conversation.voice_agent.id)

        with (
            newrelic_ctx,
            self.tracer.start_as_current_span(
                "bot_session",
                attributes={
                    "langfuse.session.id": conversation.id,
                    "conversation.id": conversation.id,
                    **trace_attributes,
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

    async def wait_for_participant(self, event: asyncio.Event, task: PipelineTask):
        try:
            await asyncio.wait_for(event.wait(), timeout=10)
            logger.info("Participant joined within 10 seconds")
        except asyncio.TimeoutError:
            logger.warning("No participant joined in 10s, cancelling bot")
            await task.cancel()  # your cleanup logic

    def setup_livekit(
        self,
        transport: LiveKitTransport,
        task: PipelineTask,
        rtvi: RTVIProcessor,
        kick_start: callable,
    ):
        timeout_event = asyncio.Event()
        timeout_task = asyncio.create_task(self.wait_for_participant(timeout_event, task))

        @transport.event_handler("on_first_participant_joined")
        async def on_first_participant_joined(transport, participant_id):
            logger.info(f"Participant joined {participant_id}")

            if not timeout_event.is_set():
                timeout_event.set()

            if not timeout_task.done():
                timeout_task.cancel()

            await kick_start()

        @transport.event_handler("on_data_received")
        async def on_data_received(transport, data, participant_id):
            json_data = json.loads(data)
            message = RTVIMessage(**json_data)
            await rtvi.handle_message(message)

        @transport.event_handler("on_participant_disconnected")
        async def on_participant_disconnected(transport, participant_id):
            logger.info(f"Participant disconnected {participant_id}")
            await task.cancel()

    @asynccontextmanager
    async def livekit_rest_helper(self):
        session = aiohttp.ClientSession()
        try:
            yield LiveKitRESTHelper(
                api_key=Config.LIVEKIT_API_KEY,
                api_secret=Config.LIVEKIT_API_SECRET,
                api_url=Config.LIVEKIT_URL,
                aiohttp_session=session,
            )
        finally:
            await session.close()

    async def run_bot(
        self,
        runner_args: RunnerArguments,
        conversation_frame: ConversationInfoFrame,
        integration: Integration,
    ):
        async with self.bot_observability(conversation_frame):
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

        context = LLMContext(
            messages=messages,
            tools=tools,
        )

        context_aggregator = LLMContextAggregatorPair(
            context,
            user_params=LLMUserAggregatorParams(
                user_turn_strategies=UserTurnStrategies(stop=[self.strategy]),
            ),
        )

        pipeline_array = [
            transport.input(),
            stt_service,
            context_aggregator.user(),
            llm_service,
            tts_service,
            transport.output(),
            context_aggregator.assistant(),
        ]

        rtvi = None
        if isinstance(transport, LiveKitTransport) or isinstance(transport, SmallWebRTCTransport):
            rtvi = RTVIProcessor()
            pipeline_array.insert(0, rtvi)

        pipeline = Pipeline(pipeline_array)

        pipelineParams = PipelineParams(
            enable_metrics=True,
            enable_usage_metrics=True,
        )

        if isinstance(transport, ZeroMqTransport):
            pipelineParams.audio_in_sample_rate = 8000
            pipelineParams.audio_out_sample_rate = 8000

        observers = [
            UsagesObserver(
                frame=conversation_frame,
                llm_context=context,
                llm_service=llm_service,
                tools=user_tools,
            ),
        ]

        if rtvi:
            observers.append(RTVIObserver(rtvi))

        task = PipelineTask(
            pipeline,
            params=pipelineParams,
            observers=observers,
            conversation_id=conversation_frame.id,
            enable_tracing=True,
            enable_turn_tracking=True,
            additional_span_attributes={
                "langfuse.trace.name": "call_" + conversation_frame.id,
                "langfuse.user.id": agent_config.user_id,
                "langfuse.session.id": conversation_frame.id,
            },
        )

        async def kick_start():
            if agent_config.llm.first_message_mode == "system":
                messages.append({"role": "user", "content": "Hello."})
                await task.queue_frames([LLMRunFrame()])
            elif agent_config.llm.first_message_mode == "static":
                message = agent_config.llm.first_message or ""
                message = pystache.render(message, conversation_frame.custom_params)
                await task.queue_frames([LLMTextFrame(message), TTSSpeakFrame(message)])

        @transport.event_handler("on_client_connected")
        async def on_client_connected(transport, client):
            logger.info("Client connected")
            await kick_start()

        if isinstance(transport, LiveKitTransport):
            self.setup_livekit(transport, task, rtvi, kick_start)

        @transport.event_handler("on_client_disconnected")
        async def on_client_disconnected(transport, client):
            logger.info("Client disconnected")
            await task.cancel()

        runner = PipelineRunner(handle_sigint=False)

        await task.queue_frame(conversation_frame)
        await runner.run(task)

        if isinstance(transport, LiveKitTransport):
            try:
                room_name = transport._client._room_name
                async with self.livekit_rest_helper() as rest_helper:
                    await rest_helper.delete_room_by_name(room_name)
                    logger.debug("LiveKit room deleted: %s", room_name)

            except Exception as exc:
                logger.exception("Failed to delete LiveKit room %s: %s", room_name, exc)

        return True
