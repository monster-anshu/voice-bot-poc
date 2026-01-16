from typing import Any, Dict

from pipecat.services.llm_service import FunctionCallParams
from pydantic import BaseModel

from pipecat_extend.frame.context import StructureContextUpdateFrame

from .types import GetTaskType, Tool


class ContextUpdateTool(Tool):
    class ConfigModel(BaseModel):
        pass

    def __init__(
        self,
        *,
        name: str,
        description: str,
        input_params: Dict[str, Any] = dict(),
        get_task: GetTaskType,
    ):
        super().__init__(
            name=name,
            description=description,
            input_params=input_params,
            get_task=get_task,
        )

    async def call(self, params: FunctionCallParams):
        updates = params.arguments
        frame = StructureContextUpdateFrame(updates)
        task = self.get_task()
        await task.queue_frame(frame)

        await params.result_callback({"sucess": True})
