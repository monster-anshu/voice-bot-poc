from pipecat.services.google.llm import GoogleLLMService
from pipecat.services.llm_service import LLMService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.openrouter.llm import OpenRouterLLMService

from config import Config
from db.mongo.voice_agent import VoiceAgent


def create_llm_service(config: VoiceAgent.LLMConfig):
    llm_service: LLMService | None = None

    if config.provider == "google":
        llm_service = GoogleLLMService(
            api_key=Config.GOOGLE_API_KEY,
            model=config.model,
            params=GoogleLLMService.InputParams(
                max_tokens=config.max_tokens,
                temperature=config.temperature,
            ),
        )

    if config.provider == "openai":
        llm_service = OpenAILLMService(
            api_key=Config.OPEN_AI_KEY,
            model=config.model,
            params=OpenAILLMService.InputParams(
                max_completion_tokens=config.max_tokens,
            ),
        )

    if config.provider == "openrouter":
        llm_service = OpenRouterLLMService(
            api_key=Config.OPEN_ROUTER_API_KEY,
            model=config.model,
            params=OpenRouterLLMService.InputParams(
                max_completion_tokens=config.max_tokens,
            ),
        )

    return llm_service
