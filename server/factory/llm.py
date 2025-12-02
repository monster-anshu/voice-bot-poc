from pipecat.services.google.llm import GoogleLLMService
from pipecat.services.llm_service import LLMService
from pipecat.services.openai.llm import OpenAILLMService

from config import Config
from db.mongo.voice_agent import LLMConfig

# gemini_llm = LLMConfig(
#     provider="google",
#     model=Config.GOOGLE_MODEL,
#     api_key=Config.GOOGLE_API_KEY,
# )

# openai_llm = LLMConfig(
#     provider="openai",
#     model="gpt-5-mini",
#     api_key=Config.OPEN_AI_KEY,
# )


def create_llm_service(config: LLMConfig):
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

    return llm_service
