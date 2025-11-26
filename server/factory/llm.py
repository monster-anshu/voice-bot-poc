from pipecat.services.google.llm import GoogleLLMService
from pipecat.services.llm_service import LLMService

from config import Config
from factory.types import LLMConfig

gemini_llm = LLMConfig(
    provider="GOOGLE",
    model=Config.GOOGLE_MODEL,
    api_key=Config.GOOGLE_API_KEY,
)


def create_llm_service(config: LLMConfig):
    llm_service: LLMService | None = None

    if config.provider == "GOOGLE":
        llm_service = GoogleLLMService(
            api_key=config.api_key,
            model=config.model,
            params=GoogleLLMService.InputParams(),
        )

    return llm_service
