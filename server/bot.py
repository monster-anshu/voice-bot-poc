import pystache
from loguru import logger
from pipecat.adapters.schemas.tools_schema import ToolsSchema
from pipecat.audio.mixers.soundfile_mixer import SoundfileMixer
from pipecat.audio.turn.smart_turn.local_smart_turn_v3 import LocalSmartTurnAnalyzerV3
from pipecat.audio.vad.silero import SileroVADAnalyzer, VADParams
from pipecat.frames.frames import LLMRunFrame, TTSSpeakFrame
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
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport

from db.mongo.connection import init_db

# Config
from factory.llm import create_llm_service
from factory.stt import create_stt_service
from factory.tools.factory import create_tools
from factory.tts import create_tts_service
from factory.types import Integration
from pipecat_extend.frame.conversation import ConversationInfoFrame
from pipecat_extend.observers.usage import UsagesObserver
from pipecat_extend.transports.asyncio_queue import AsyncIoQueueParams, AsyncIoQueueTransport
from pipecat_extend.transports.ray_queue import RayQueueParams, RayQueueTransport
from pipecat_extend.transports.types import (
    AsyncIOQueueRunnerArguments,
    RayQueueRunnerArguments,
    ZeroMqRunnerArguments,
)
from pipecat_extend.transports.zeromq import ZeroMqParams, ZeroMqTransport
from serializers.acefone import AcefoneFrameSerializer
from services.integration import IntegrationService


class VoiceBotRunner:
    def __init__(self):
        self.turn_analyzer = LocalSmartTurnAnalyzerV3()
        self.vad_analyzer = SileroVADAnalyzer(params=VADParams(start_secs=0.2, stop_secs=0.2))
        self.audio_in_filter = None

    def prepare_transport(
        self,
        runner_args: RunnerArguments,
        conversation_frame: ConversationInfoFrame,
    ):
        transport = None  # initialize upfront

        # audio_out_mixer = SoundfileMixer(
        #     sound_files={"sound": "output.wav"},
        #     default_sound="sound",
        #     volume=1,
        # )

        audio_out_mixer = None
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
                        turn_analyzer=self.turn_analyzer,
                        vad_analyzer=self.vad_analyzer,
                        audio_out_mixer=audio_out_mixer,
                        audio_in_filter=self.audio_in_filter,
                    ),
                )

            case SmallWebRTCRunnerArguments():
                transport = SmallWebRTCTransport(
                    params=TransportParams(
                        audio_in_enabled=True,
                        audio_out_enabled=True,
                        video_in_enabled=False,
                        video_out_enabled=False,
                        turn_analyzer=self.turn_analyzer,
                        vad_analyzer=self.vad_analyzer,
                        audio_out_mixer=audio_out_mixer,
                        audio_in_filter=self.audio_in_filter,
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
                        turn_analyzer=self.turn_analyzer,
                        vad_analyzer=self.vad_analyzer,
                        audio_out_mixer=audio_out_mixer,
                        audio_in_filter=self.audio_in_filter,
                    ),
                )

            case AsyncIOQueueRunnerArguments():
                transport = AsyncIoQueueTransport(
                    input=runner_args.input,
                    output=runner_args.output,
                    params=AsyncIoQueueParams(
                        audio_in_enabled=True,
                        audio_out_enabled=True,
                        serializer=serializer,
                        turn_analyzer=self.turn_analyzer,
                        vad_analyzer=self.vad_analyzer,
                        audio_out_mixer=audio_out_mixer,
                        audio_in_filter=self.audio_in_filter,
                    ),
                )

            case RayQueueRunnerArguments():
                transport = RayQueueTransport(
                    input=runner_args.input,
                    output=runner_args.output,
                    params=RayQueueParams(
                        audio_in_enabled=True,
                        audio_out_enabled=True,
                        serializer=serializer,
                        turn_analyzer=self.turn_analyzer,
                        vad_analyzer=self.vad_analyzer,
                        audio_out_mixer=audio_out_mixer,
                        audio_in_filter=self.audio_in_filter,
                    ),
                )

        if not transport:
            raise RuntimeError("Invalid Transport")

        return transport

    async def run_bot(
        self,
        runner_args: RunnerArguments,
        conversation_frame: ConversationInfoFrame,
        integration: Integration,
    ):
        transport = self.prepare_transport(runner_args, conversation_frame)

        """Main bot logic."""
        logger.info("Starting bot")
        agent_config = conversation_frame.voice_agent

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
        )
        standard_tools = []
        for tool in user_tools:
            llm_service.register_function(tool.name, tool.call)
            standard_tools.append(tool.schema)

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

        # stt_mute_processor = STTMuteFilter(
        #     config=STTMuteConfig(
        #         strategies={
        #             STTMuteStrategy.MUTE_UNTIL_FIRST_BOT_COMPLETE,
        #             STTMuteStrategy.FUNCTION_CALL,
        #         }
        #     ),
        # )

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

        task = PipelineTask(
            pipeline,
            params=PipelineParams(
                enable_metrics=True,
                enable_usage_metrics=True,
                # audio_in_sample_rate=8000,
                # audio_out_sample_rate=8000,
            ),
            observers=[
                RTVIObserver(rtvi),
                UsagesObserver(
                    frame=conversation_frame,
                    llm_context=context,
                    llm_service=llm_service,
                ),
            ],
            conversation_id=conversation_frame.id,
            enable_tracing=False,
            enable_turn_tracking=False,
        )

        @transport.event_handler("on_client_connected")
        async def on_client_connected(transport, client):
            logger.info("Client connected")
            if agent_config.llm.first_message_mode == "system":
                # Kick off the conversation
                role = "system"
                messages.append({"role": role, "content": "Start the conversation"})
                await task.queue_frames([LLMRunFrame()])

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


async def bot(runner_args: SmallWebRTCRunnerArguments):
    """Main bot entry point."""
    await init_db()
    integration_service = IntegrationService()
    voice_agent, integration = await integration_service.get_static_integration()

    webrtc_connection: SmallWebRTCConnection = runner_args.webrtc_connection

    conversation_frame = ConversationInfoFrame(
        id=webrtc_connection.pc_id,
        voice_agent=voice_agent,
        stream_id=webrtc_connection.pc_id + "_STREAM",
        user_id=voice_agent.user_id,
    )

    # logger.remove()  # Remove default handler
    # logger.add(sys.stderr, level="INFO")

    await voice_agent_runner.run_bot(
        runner_args=runner_args,
        conversation_frame=conversation_frame,
        integration=integration,
    )


if __name__ == "__main__":
    from pipecat.runner.run import main

    voice_agent_runner = VoiceBotRunner()
    main()
