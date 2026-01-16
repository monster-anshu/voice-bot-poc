from typing import List

from beanie import Document
from pipecat.processors.aggregators.llm_context import LLMContextMessage

from pipecat_extend.frame.conversation import CallType


class VoiceAgentFlow(Document):
    llm_context: List[LLMContextMessage]
    u_id: int
    c_id: str
    type: CallType

    class Settings:
        name = "voice_agents_flow"
