from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

from config import Config


@dataclass
class BaseProviderConfig(ABC):
    provider: str
    model: str
    api_key: str

    @abstractmethod
    def get_type(self) -> str:
        """Return the configuration type (stt/tts/llm)"""
        pass


@dataclass
class STTConfig(BaseProviderConfig):
    def get_type(self) -> str:
        return "stt"


@dataclass
class TTSConfig(BaseProviderConfig):
    voice_id: Optional[str] = None

    def get_type(self) -> str:
        return "tts"


@dataclass
class LLMConfig(BaseProviderConfig):
    def get_type(self) -> str:
        return "llm"



gemini_llm = LLMConfig(
    provider="GOOGLE",
    model=Config.GOOGLE_MODEL,
    api_key=Config.GOOGLE_API_KEY
)

