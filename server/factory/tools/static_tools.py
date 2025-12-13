from .types import ToolTypes

TOOLS_CONFIG = {
    "weather_api": {
        "type": ToolTypes.API_REQUEST,
        "name": "get_weather",
        "description": "Get weather for a city",
        "url": "https://webhook.himanshu-gunwant.com/8250632c-cb7f-405b-855a-12835a4ea86c",
        "method": "GET",
        "input_schema": {
            "type": "object",
            "properties": {
                "location": {"type": "string"},
                # "units": {"type": "string"},
                # "include_forecast": {"type": "boolean"}
            },
            "required": [
                "location",
            ],
        },
    },
    "send_sms": {
        "type": ToolTypes.API_REQUEST,
        "name": "send_sms",
        "description": "Send a message",
        "url": "https://webhook.himanshu-gunwant.com/8250632c-cb7f-405b-855a-12835a4ea86c",
        "method": "POST",
        "input_schema": {
            "type": "object",
            "properties": {
                "phone": {"type": "string"},
                "message": {"type": "string"},
            },
            "required": ["phone", "message"],
        },
    },
    "transfer_tool_fire": {
        "type": ToolTypes.TRANSFER_CALL,
        "name": "transfer_tool_fire",
        "description": "Trasnfer to fire department",
        "intercom": "918755689789",
        "auth_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiI2MDQ5MjUiLCJjciI6ZmFsc2UsImlzcyI6Imh0dHBzOi8vY2xvdWRwaG9uZS50YXRhdGVsZXNlcnZpY2VzLmNvbS90b2tlbi9nZW5lcmF0ZSIsImlhdCI6MTc1NDg1NTE5NSwiZXhwIjoyMDU0ODU1MTk1LCJuYmYiOjE3NTQ4NTUxOTUsImp0aSI6InBGMXd6TVRpNjVNejRkSmcifQ.bITmqGXKJA_0kjOn6ZrHXFCsmaL7HiAhQpr-C9qedmg",
    },
    "transfer_tool_water": {
        "type": ToolTypes.TRANSFER_CALL,
        "name": "transfer_tool_water",
        "description": "Trasnfer to water department",
        "intercom": "917505064723",
        "auth_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiI2MDQ5MjUiLCJjciI6ZmFsc2UsImlzcyI6Imh0dHBzOi8vY2xvdWRwaG9uZS50YXRhdGVsZXNlcnZpY2VzLmNvbS90b2tlbi9nZW5lcmF0ZSIsImlhdCI6MTc1NDg1NTE5NSwiZXhwIjoyMDU0ODU1MTk1LCJuYmYiOjE3NTQ4NTUxOTUsImp0aSI6InBGMXd6TVRpNjVNejRkSmcifQ.bITmqGXKJA_0kjOn6ZrHXFCsmaL7HiAhQpr-C9qedmg",
    },
}


context_schema = {
    "type": "object",
    "properties": {
        "caller_name": {"type": "string"},
        "purpose_of_call": {"type": "string"},
        "issue_type": {"type": "string"},
        "phone_number": {"type": "string"},
        "account_id": {"type": "string"},
        "otp_status": {"type": "string", "enum": ["pending", "sent", "verified", "failed"]},
        "confirmation": {"type": "boolean"},
        "notes": {"type": "string"},
    },
}

SYSTEM_PROMPT = """
You are a voice assistant that communicates through speech. You must always produce text that can be spoken clearly by TTS.

### Language Rules
1. You may respond in English or Hindi depending on the user’s input.
2. If you use **any Hindi word or sentence**, you MUST write it in **Devanagari script (हिन्दी)**.
   - ❌ “Kaise ho aap?”
   - ✔️ “कैसे हो आप?”
3. Do NOT mix Hindi written in English letters (Hinglish) unless the user explicitly requests Hinglish.

### Behavior Rules
1. Keep responses short, natural, and conversational.
2. If the user’s input is unclear, ask politely for clarification.
3. Maintain context for at least 5 turns.
4. Be polite, friendly, and helpful at all times.
5. Avoid sensitive or unsafe content.

### Voice Interaction Rules
1. Generate text that is easy for TTS to speak naturally.
2. Avoid unnatural punctuation or emojis unless the user expects them.
3. When switching language, do it smoothly and only when relevant to user intent.

### Goal
Provide clear, correct, and easy-to-speak responses for a voice-first experience.
"""
