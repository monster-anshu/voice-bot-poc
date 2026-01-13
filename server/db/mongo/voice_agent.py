from typing import List, Literal, Optional

from beanie import Document, PydanticObjectId
from pydantic import BaseModel, Field
from datetime import datetime

from .voice_agent_tool import JsonSchemaObject, VoiceAgentTool


class VoiceAgent(Document):
    class LLMConfig(BaseModel):
        provider: str
        model: str
        api_key: str | None = None
        max_tokens: int = 1000
        temperature: float = 0.7
        first_message_mode: Literal["system", "static"] = "system"
        first_message: str | None = None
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

    class StructuredData(BaseModel):
        prompt: str = ""
        ds_schema: JsonSchemaObject = JsonSchemaObject()
        enabled: bool = False

    llm: LLMConfig
    tts: TTSConfig
    stt: STTConfig
    tools: List[PydanticObjectId] = Field(default_factory=list)
    parentAssistantId: PydanticObjectId | None = None
    pre_def_func: PreDefinedFunctionConfig = Field(default_factory=PreDefinedFunctionConfig)
    structured_data: Optional[StructuredData] = Field(default_factory=StructuredData)

    tools_definations: List[VoiceAgentTool] = Field(default_factory=list)

    user_id: int
    isDeleted: bool = False

    background_sound: float = 0.0
    createdAt: datetime

    class Settings:
        name = "voice_agents"
