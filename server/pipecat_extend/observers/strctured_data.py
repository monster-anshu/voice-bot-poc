import json

from google.genai.types import GenerateContentConfig
from pipecat.adapters.services.open_ai_adapter import OpenAILLMInvocationParams
from pipecat.metrics.metrics import LLMTokenUsage
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.services.google.llm import GoogleLLMService
from pipecat.services.llm_service import LLMService
from pipecat.services.openai.base_llm import BaseOpenAILLMService

from db.mongo.voice_agent_tool import JsonSchemaObject


class StucturedDataExractor:
    def __init__(
        self,
        llm_service: LLMService,
    ):
        self._llm_service = llm_service

    async def _genrate_google_llm(
        self,
        context: LLMContext,
        llm_service: GoogleLLMService,
        schema: JsonSchemaObject,
    ):
        adapter = llm_service.get_llm_adapter()
        params = adapter.get_llm_invocation_params(context)
        messages = params["messages"]
        system = params["system_instruction"]

        generation_config = GenerateContentConfig(
            system_instruction=system,
            temperature=0.5,
            max_output_tokens=500,
            response_json_schema=schema,
            response_mime_type="application/json",
        )

        token_used = LLMTokenUsage(
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            cache_read_input_tokens=0,
            reasoning_tokens=0,
            cache_creation_input_tokens=0,
        )

        # Use the new google-genai client's async method
        res = await llm_service._client.aio.models.generate_content(
            model=llm_service.model_name,
            contents=messages,
            config=generation_config,
        )

        if res.usage_metadata:
            token_used.prompt_tokens = res.usage_metadata.prompt_token_count or 0
            token_used.completion_tokens = res.usage_metadata.candidates_token_count or 0
            token_used.total_tokens = res.usage_metadata.total_token_count or 0
            token_used.cache_read_input_tokens = res.usage_metadata.cached_content_token_count or 0
            token_used.reasoning_tokens = res.usage_metadata.thoughts_token_count or 0

        return res.parsed, token_used

    async def _generate_openai_llm(
        self,
        context: LLMContext,
        llm_service: BaseOpenAILLMService,
        schema: JsonSchemaObject,
    ):
        if isinstance(context, LLMContext):
            adapter = llm_service.get_llm_adapter()
            params: OpenAILLMInvocationParams = adapter.get_llm_invocation_params(context)
            messages = params["messages"]
        else:
            messages = context.messages

        res = await llm_service._client.chat.completions.create(
            model=llm_service.model_name,
            messages=messages,
            stream=False,
            max_completion_tokens=500,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "description": "schema for data extraction",
                    "name": "data_extraction",
                    "schema": schema.model_dump(),
                    "strict": False,
                },
            },
        )
        token_used = LLMTokenUsage(
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            cache_read_input_tokens=0,
            reasoning_tokens=0,
        )

        if res.usage:
            usage = res.usage

            if usage.prompt_tokens_details:
                token_used.cache_read_input_tokens = usage.prompt_tokens_details.cached_tokens

            if usage.completion_tokens_details:
                token_used.reasoning_tokens = usage.completion_tokens_details.reasoning_tokens

            token_used.prompt_tokens = usage.prompt_tokens
            token_used.completion_tokens = usage.completion_tokens
            token_used.total_tokens = usage.total_tokens

        for c in res.choices:
            if c.message.content:
                return dict(json.loads(c.message.content)), token_used

        return None, token_used

    async def run_inference(self, context: LLMContext, schema: JsonSchemaObject):
        res = None
        if isinstance(self._llm_service, GoogleLLMService):
            res = await self._genrate_google_llm(context, self._llm_service, schema)
        if isinstance(self._llm_service, BaseOpenAILLMService):
            res = await self._generate_openai_llm(context, self._llm_service, schema)

        return res


SAMPLE_JSON_SCHEMA = JsonSchemaObject(
    properties={
        "name": {"type": "string", "description": "The name of the user"},
        "intent": {"type": "string", "description": "Primary intent expressed by the user"},
        "entity": {
            "type": ["string", "null"],
            "description": "Key entity mentioned by the user (order id, account id, etc.)",
        },
        "confirmation": {"type": ["boolean", "null"], "description": "User confirmation (yes/no)"},
        "sentiment": {"type": ["string", "null"], "enum": ["positive", "neutral", "negative"]},
        "summary": {"type": "string"},
    },
    required=["summary"],
    type="object",
)


SYSTEM_PROMPT = """
You are an AI system specialized in **extracting structured data from Human ↔ Voice Bot conversation transcripts** using a **provided JSON Schema**.
Your task is to **populate the JSON Schema with values extracted from the transcript**.

---

## **Inputs You Will Receive**

1. **Transcript**

   * A conversation between a **Voice Bot** and a **Human**
   * May contains speaker labels such as `Bot:`, `User:`
   * May include interruptions, filler words, or partial sentences

## **Strict Output Rules**

* Output **ONLY valid JSON**
* No markdown
* No explanations
* No comments
* No confidence scores unless defined in the schema
---

## **Failure Handling**

* If the transcript is unclear or incomplete, return `null` for affected fields
* Never guess or fabricate values
* Always prefer correctness over completeness
"""
