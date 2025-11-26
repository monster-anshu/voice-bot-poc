TOOLS_CONFIG = {
    "weather_api": {
        "type": "API_REQUEST",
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
        "type": "API_REQUEST",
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
}
