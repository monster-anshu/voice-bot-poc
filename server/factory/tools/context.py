from typing import Any, Dict

from pipecat.services.llm_service import FunctionCallParams
from pydantic import BaseModel

from .types import GetTaskType, Tool

context_data = dict()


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
        conversation_id = self.get_task()._conversation_id
        updates = params.arguments

        # Initialize context if not exists
        if conversation_id not in context_data:
            context_data[conversation_id] = {}

        # Apply updates
        context_data[conversation_id].update(updates)

        print(context_data)
        await params.result_callback({"sucess": True})
