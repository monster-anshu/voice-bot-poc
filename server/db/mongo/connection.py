from config import Config

Config()

from beanie import init_beanie
from pymongo import AsyncMongoClient

from .default_integrations import DefaultIntegration
from .token_usages import TokenUsages
from .voice_agent import VoiceAgent
from .voice_agent_flow import VoiceAgentFlow
from .voice_agent_structured_output import VoiceAgentStructuredOutput
from .voice_agent_tool import VoiceAgentTool


async def init_db():
    default_client = AsyncMongoClient(Config.MONGO_DB_MAIN_URL)
    await default_client.aconnect()
    database = default_client.get_default_database()
    await init_beanie(
        database=database,
        document_models=[
            VoiceAgent,
            TokenUsages,
            VoiceAgentFlow,
            DefaultIntegration,
            VoiceAgentTool,
            VoiceAgentStructuredOutput,
        ],
    )
    return default_client
