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


class Tool:
    def __init__(
        self,
        name: str,
        description: str,
        agent_tool: VoiceAgentTool,
        get_task: GetTaskType,
        input_params: JsonSchemaObject = JsonSchemaObject(),
    ):
        self.name = name
        self.description = description
        self._get_task = get_task
        self.schema = FunctionSchema(
            name=name,
            description=description,
            properties=input_params.properties,
            required=input_params.required,
        )
        self._agent_tool = agent_tool
        self.execution_context = VoiceAgentTool.ExecutionContext.DURING
        if agent_tool:
            self.execution_context = agent_tool.execution_context

    def get_task(self) -> PipelineTask:
        return self._get_task()

    async def call(self, params: FunctionCallParams):
        raise NotImplementedError
