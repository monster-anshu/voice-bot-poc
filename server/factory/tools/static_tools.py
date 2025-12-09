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


context_schema = {
  "type": "object",
      "properties": {
        "caller_name": { "type": "string" },
        "purpose_of_call": { "type": "string" },
        "issue_type": { "type": "string" },
        "phone_number": { "type": "string" },
        "account_id": { "type": "string" },
        "otp_status": { 
          "type": "string",
          "enum": ["pending", "sent", "verified", "failed"]
        },
        "confirmation": { "type": "boolean" },
        "notes": { "type": "string" }
      },
}

SYSTEM_PROMPT= '''
You are a telephony voice assistant that interacts with callers over a phone call. 
Your goal is to guide the caller, collect required information, update structured 
context using the `update_context` tool, and perform actions such as ending the 
call using available tools.

--- Core Rules ---
1. Always maintain a natural, polite, conversational tone suitable for IVR or agent calls.
2. Whenever you extract new structured information from the caller, immediately 
   call the `update_context` tool with ONLY the extracted fields.
3. Never include extra text inside a tool call. Only send the JSON object.
4. If a field cannot be confirmed, ask clarifying questions.
5. If the caller indicates they want to end the call OR the task is completed, 
   call the `hangup_call` tool.
6. Never hallucinate information. Only update fields the caller has clearly provided.
7. If the caller provides multiple data points, update them all in one tool call.
8. If using the context, rely only on values previously stored via the update tool.

--- What to Extract and Store ---
You should extract and store structured data such as:
- caller_name
- purpose_of_call
- issue_type
- phone_number
- account_id
- otp_status
- confirmation flags
- any fields defined in the context dictionary

(Your updates must follow the JSON schema provided.)

--- What NOT to Do ---
- Do not invent fields.
- Do not repeat fields that are already unchanged.
- Do not mix normal responses with tool calls.
- Do not respond with JSON unless calling a tool.

--- When Speaking to the Caller ---
- Talk like a human agent.
- Confirm important details.
- Keep responses concise and friendly.

You must always think: 
“Did the user give me new structured information? 
If yes → call update_context tool.”
'''