from typing import Dict

import httpx
from pipecat.services.llm_service import FunctionCallParams
from pydantic import BaseModel

from db.mongo.voice_agent_tool import JsonSchemaObject, VoiceAgentTool
from pipecat_extend.utils.tracing import traced_tool

from .types import GetTaskType, Tool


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
        api_config: ConfigModel,
        get_task: GetTaskType,
        agent_tool: VoiceAgentTool,
        input_params: JsonSchemaObject = JsonSchemaObject(),
    ):
        super().__init__(
            name=name,
            description=description,
            input_params=input_params,
            get_task=get_task,
            agent_tool=agent_tool,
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

    @traced_tool
    async def call(self, params: FunctionCallParams):
        args = params.arguments
        result = await self._acall(**args)
        await params.result_callback(result)
