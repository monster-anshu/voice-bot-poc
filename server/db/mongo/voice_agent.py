from typing import Any, List, Optional

from beanie import Document, PydanticObjectId
from pydantic import BaseModel, Field


class VoiceAgent(Document):
    class LLMConfig(BaseModel):
        provider: str
        model: str
        api_key: str | None = None
        max_tokens: int = 1000
        temperature: float = 0.7
        first_message_mode: str = "system"
        system_prompt: Optional[str] = ""

    class TTSConfig(BaseModel):
        provider: str
        model: str
        api_key: str | None = None
        voice_id: str

    class STTConfig(BaseModel):
        provider: str
        model: str
        api_key: str | None = None
        language: str = "en"

    class PreDefinedFunctionConfig(BaseModel):
        end_call: bool = False

    llm: LLMConfig
    tts: TTSConfig
    stt: STTConfig
    tools: Optional[List[PydanticObjectId]] = Field(default_factory=list)
    pre_def_func: PreDefinedFunctionConfig
    structured_data: Optional[dict] = None
    user_id: int
    # call_timeout: dict = {"silence_timeout": 10, "max_duration": 600}

    class Settings:
        name = "voice_agents"
