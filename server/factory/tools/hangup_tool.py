from pipecat.frames.frames import EndFrame
from pipecat.services.llm_service import FunctionCallParams

from db.mongo.voice_agent_tool import VoiceAgentTool
from pipecat_extend.utils.tracing import traced_tool

from .types import GetTaskType, Tool


class HangupTool(Tool):
    def __init__(
        self,
        *,
        name: str,
        description: str,
        agent_tool: VoiceAgentTool,
        get_task: GetTaskType,
    ):
        super().__init__(
            name=name,
            description=description,
            get_task=get_task,
            agent_tool=agent_tool,
        )
        self.execution_context = VoiceAgentTool.ExecutionContext.DURING

    @traced_tool
    async def call(self, params: FunctionCallParams):
        task = self.get_task()
        await task.queue_frame(EndFrame("hangup_tool"))
        await params.result_callback({"success": True})
