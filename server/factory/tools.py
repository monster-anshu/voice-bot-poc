from typing import Any, Callable, Dict

import httpx
from pipecat.adapters.schemas.function_schema import FunctionSchema
from pipecat.frames.frames import EndFrame
from pipecat.pipeline.task import PipelineTask
from pipecat.services.llm_service import FunctionCallParams
from pydantic import BaseModel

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


class Tool:
    def __init__(
        self,
        name: str,
        description: str,
        input_params: Dict[str, Any],
        get_task: Callable[[Any], PipelineTask],
    ):
        self.name = name
        self.description = description
        self._get_task = get_task
        self.schema = FunctionSchema(
            name=name,
            description=description,
            properties=input_params.get("properties", {}),
            required=input_params.get("required", []),
        )

    def get_task(self) -> PipelineTask:
        return self._get_task()

    async def call(self, params: FunctionCallParams):
        raise NotImplementedError


class ApiTool(Tool):
    class ConfigModel(BaseModel):
        url: str
        method: str
        headers: Dict[str, str] | None = None

    def __init__(
        self,
        *,
        name: str,
        description: str,
        input_params: Dict[str, Any],
        get_task: Callable[[Any], PipelineTask],
        api_config: ConfigModel,
    ):
        super().__init__(
            name=name,
            description=description,
            input_params=input_params,
            get_task=get_task,
        )
        self.api_config = api_config

    async def _acall(self, **kwargs):
        async with httpx.AsyncClient() as client:
            response = await client.request(
                method=self.api_config.method,
                url=self.api_config.url,
                headers=self.api_config.headers,
                json=kwargs,
            )
        return response.json()

    async def call(self, params: FunctionCallParams):
        args = params.arguments
        result = await self._acall(**args)
        await params.result_callback(result)


class HangupTool(Tool):
    def __init__(
        self,
        *,
        name: str,
        description: str,
        input_params: Dict[str, Any] = dict(),
        get_task: Callable[[Any], PipelineTask],
    ):
        super().__init__(
            name=name,
            description=description,
            input_params=input_params,
            get_task=get_task,
        )

    async def call(self, params: FunctionCallParams):
        task = self.get_task()
        await task.queue_frame(EndFrame())
        await params.result_callback({"success": True})


def create_tools(
    get_task: Callable[[Any], PipelineTask],
):
    tools: list[Tool] = []
    hangup_tool = HangupTool(name="hangup_call", description="Hangup the call.", get_task=get_task)
    tools.append(hangup_tool)
    for _, t in TOOLS_CONFIG.items():
        tool: Tool | None = None

        if t["type"] == "API_REQUEST":
            tool = ApiTool(
                name=t["name"],
                description=t["description"],
                input_params=t["input_schema"],
                api_config=ApiTool.ConfigModel(headers={}, method=t["method"], url=t["url"]),
                get_task=get_task,
            )

        if tool:
            tools.append(tool)

    return tools
