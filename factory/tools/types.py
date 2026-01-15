from typing import Callable

from pipecat.adapters.schemas.function_schema import FunctionSchema
from pipecat.pipeline.task import PipelineTask
from pipecat.services.llm_service import FunctionCallParams

from db.mongo.voice_agent_tool import JsonSchemaObject, VoiceAgentTool

GetTaskType = Callable[[], PipelineTask]


class ToolTypes:
    API_REQUEST = "api_request"
    TRANSFER_CALL = "transfer"
    HANGUP_CALL = "hangup"


class Tool(FunctionSchema):
    def __init__(
        self,
        *,
        name: str,
        description: str,
        agent_tool: VoiceAgentTool,
        get_task: GetTaskType,
        input_params: JsonSchemaObject = JsonSchemaObject(),
    ):
        super().__init__(
            name=name,
            description=description,
            properties=input_params.properties or dict(),
            required=input_params.required or [],
        )
        self._get_task = get_task
        self._agent_tool = agent_tool
        self._tracing_enabled = True
        self.execution_context = VoiceAgentTool.ExecutionContext.DURING
        if agent_tool:
            self.execution_context = agent_tool.execution_context

    def get_task(self) -> PipelineTask:
        return self._get_task()

    async def call(self, params: FunctionCallParams):
        raise NotImplementedError
