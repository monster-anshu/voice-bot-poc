from db.mongo.voice_agent_tool import VoiceAgentTool
from factory.tools.types import ToolTypes

from .types import ToolTypes

TOOLS_CONFIG = [
    VoiceAgentTool(
        name="get_weather",
        description="Get weather for a city",
        type=ToolTypes.API_REQUEST,
        url="https://webhook.himanshu-gunwant.com/8250632c-cb7f-405b-855a-12835a4ea86c",
        method="POST",
        request_body={
            "type": "object",
            "properties": {"location": {"type": "string"}},
            "required": ["location"],
        },
        request_headers={
            "acefone_bot": "working fine",
        },
        user_id=4336,
    ),
    VoiceAgentTool(
        name="transfer_tool_fire",
        description="Trasnfer to fire department",
        type=ToolTypes.TRANSFER_CALL,
        request_headers={
            "Authorization": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiI2MDQ5MjUiLCJjciI6ZmFsc2UsImlzcyI6Imh0dHBzOi8vY2xvdWRwaG9uZS50YXRhdGVsZXNlcnZpY2VzLmNvbS90b2tlbi9nZW5lcmF0ZSIsImlhdCI6MTc1NDg1NTE5NSwiZXhwIjoyMDU0ODU1MTk1LCJuYmYiOjE3NTQ4NTUxOTUsImp0aSI6InBGMXd6TVRpNjVNejRkSmcifQ.bITmqGXKJA_0kjOn6ZrHXFCsmaL7HiAhQpr-C9qedmg",
        },
        intercom="91750506473",
        user_id=4336,
    ),
]
