from dataclasses import dataclass

from loguru import logger
from pipecat.adapters.schemas.tools_schema import ToolsSchema
from pipecat.frames.frames import LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair
from pipecat.processors.filters.stt_mute_filter import STTMuteConfig, STTMuteFilter, STTMuteStrategy
from pipecat.processors.transcript_processor import TranscriptProcessor
from pipecat.transports.base_transport import BaseTransport

from db.mongo.voice_agent import VoiceAgent

# Config
from factory.llm import create_llm_service
from factory.stt import create_stt_service
from factory.tools.factory import create_tools
from factory.tts import create_tts_service

# from processor.langchain import LangchainProcessor


@dataclass
class ConversationInfo:
    id: str
    streamId: str
    agent_id: str


class VoiceBotRunner:
    def __init__(self):
        pass

    async def run_bot(
        self,
        transport: BaseTransport,
        agent_config: VoiceAgent,
        info: ConversationInfo,
    ):
        """Main bot logic."""
        logger.info("Starting bot")

        # redis_config_for_bot = await redisClient.hgetall("voice_bot_config")
        # bot_config = BotConfig(**redis_config_for_bot)
        # bot_config.system_prompt = "You are a voice bot"

        # Speech-to-Text service
        stt_service = create_stt_service(config=agent_config.stt)

        # Text-to-Speech service
        tts_service = create_tts_service(config=agent_config.tts)

        def get_task():
            return task

        # LLM service
        llm_service = create_llm_service(config=agent_config.llm)

        if stt_service is None or tts_service is None or llm_service is None:
            logger.info(f"STT Service {stt_service}")
            logger.info(f"TTS Service {tts_service}")
            logger.info(f"LLM Service {llm_service}")
            logger.error("Invalid services")
            return False

        # Tools
        user_tools = create_tools(get_task=get_task)
        standard_tools = []
        for tool in user_tools:
            llm_service.register_function(tool.name, tool.call)
            standard_tools.append(tool.schema)

        tools = ToolsSchema(standard_tools=standard_tools)

        # agent = get_agent(
        #     config=gemini_llm,
        #     system_prompt=bot_config.system_prompt,
        #     get_task=get_task,
        # )

        # llm = LangchainProcessor(chain=agent, participant_id=info.id)

        messages = [
            {
                "role": "system",
                "content": agent_config.llm.system_prompt,
            },
        ]
        context = LLMContext(messages=messages, tools=tools)
        context_aggregator = LLMContextAggregatorPair(context)

        transcript = TranscriptProcessor()

        stt_mute_processor = STTMuteFilter(
            config=STTMuteConfig(
                strategies={
                    STTMuteStrategy.MUTE_UNTIL_FIRST_BOT_COMPLETE,
                    STTMuteStrategy.FUNCTION_CALL,
                }
            ),
        )

        # Pipeline - assembled from reusable components
        pipeline = Pipeline(
            [
                transport.input(),
                stt_service,
                transcript.user(),
                stt_mute_processor,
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
            # observers=[LLMLogObserver()],
            params=PipelineParams(
                enable_metrics=True,
                enable_usage_metrics=True,
            ),
        )

        @transport.event_handler("on_client_connected")
        async def on_client_connected(transport, client):
            logger.info("Client connected")
            # Kick off the conversation
            messages.append({"role": "system", "content": "Start the conversation"})
            await task.queue_frames([LLMRunFrame()])

        @transport.event_handler("on_client_disconnected")
        async def on_client_disconnected(transport, client):
            logger.info("Client disconnected")
            await task.cancel()

        @transcript.event_handler("on_transcript_update")
        async def handle_update(processor, frame):
            for message in frame.messages:
                logger.info(f"{message.role}: {message.content}")

        runner = PipelineRunner(handle_sigint=False)

        await runner.run(task)
