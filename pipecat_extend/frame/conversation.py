from dataclasses import dataclass
from enum import Enum

from pipecat.frames.frames import SystemFrame

from db.mongo.voice_agent import VoiceAgent


@dataclass
class ConversationPermissions:
    transfer_tool: bool = False


class CallType(str, Enum):
    WEB = "web"
    PSTN = "pstn"


@dataclass
class ConversationInfoFrame(SystemFrame):
    id: str

    def __init__(
        self,
        id: str,
        voice_agent: VoiceAgent,
        stream_id: str,
        user_id: int,
        custom_params: dict,
        call_type: CallType,
        permissions: ConversationPermissions = ConversationPermissions(),
    ):
        self.name = "ConversationInfo"
        self.__post_init__()
        self.id = id
        self.voice_agent = voice_agent
        self.stream_id = stream_id
        self.user_id = user_id
        self.custom_params = custom_params
        self.permissions = permissions
        self.call_type = call_type
