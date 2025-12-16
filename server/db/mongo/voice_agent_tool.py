from datetime import datetime
from typing import Any, Dict, List, Optional

from beanie import Document
from pydantic import BaseModel, Field


class JsonSchemaObject(BaseModel):
    type: Optional[str] = None
    properties: Dict[str, Any] = Field(default_factory=dict)
    required: Optional[List[str]] = Field(default_factory=list)


class VoiceAgentTool(Document):
    name: str = ""
    description: str = ""
    type: Optional[str] = None

    # api_request
    url: Optional[str] = None
    method: Optional[str] = Field(default=None)
    request_body: JsonSchemaObject = Field(default_factory=dict)
    response_body: JsonSchemaObject = Field(default_factory=dict)
    request_headers: Dict[str, str] = Field(default_factory=dict)

    # transfer
    destination: Optional[str] = None

    user_id: int
    isDeleted: bool = False
    deletedAt: Optional[datetime] = None

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "voice_tools"
