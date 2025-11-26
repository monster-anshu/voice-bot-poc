from typing import Any, Dict

from pipecat.frames.frames import EndFrame
from pipecat.services.llm_service import FunctionCallParams

from .types import GetTaskType, Tool


class HangupTool(Tool):
    def __init__(
        self,
        *,
        name: str,
        description: str,
        get_task: GetTaskType,
        input_params: Dict[str, Any] = dict(),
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
