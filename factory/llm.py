from pipecat.services.google.llm import GoogleLLMService
from pipecat.services.llm_service import LLMService
from pipecat.services.openai.base_llm import BaseOpenAILLMService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.openrouter.llm import OpenRouterLLMService

from config import Config
from db.mongo.default_integrations import DefaultIntegration
from db.mongo.voice_agent import VoiceAgent


def create_llm_service(config: VoiceAgent.LLMConfig, integration: DefaultIntegration):
    llm_service: LLMService | None = None

    if config.provider == "google":
        llm_service = GoogleLLMService(
            api_key=integration.api_key,
            model=config.model,
            params=GoogleLLMService.InputParams(
                max_tokens=config.max_tokens,
                temperature=config.temperature,
            ),
        )

    if config.provider == "openai":
        llm_service = OpenAILLMService(
            api_key=integration.api_key,
            model=config.model,
            params=OpenAILLMService.InputParams(
                max_completion_tokens=config.max_tokens,
                # temperature=config.temperature,
            ),
        )

    if config.provider == "openrouter":
        llm_service = OpenRouterLLMService(
            api_key=integration.api_key,
            model=config.model,
            params=OpenRouterLLMService.InputParams(
                max_completion_tokens=config.max_tokens,
                temperature=config.temperature,
            ),
        )

    # TODO: remove later
    # if isinstance(llm_service, BaseOpenAILLMService):

    #     def set_full_model_name(full_model_name: str):
    #         llm_service.set_model_name(full_model_name)

    #     llm_service.set_full_model_name = set_full_model_name
    #     llm_service.get_full_model_name = lambda: config.model
    #     delattr(llm_service, "_full_model_name")

    return llm_service
