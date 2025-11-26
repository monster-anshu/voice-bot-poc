from typing import Any, Callable, Dict

from pipecat.adapters.schemas.function_schema import FunctionSchema
from pipecat.pipeline.task import PipelineTask
from pipecat.services.llm_service import FunctionCallParams

GetTaskType = Callable[[], PipelineTask]


class Tool:
    def __init__(
        self,
        name: str,
        description: str,
        get_task: GetTaskType,
        input_params: Dict[str, Any] = dict(),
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
