import httpx
from loguru import logger
from pipecat.services.llm_service import FunctionCallParams

from config import Config
from db.mongo.voice_agent_tool import JsonSchemaObject, VoiceAgentTool
from pipecat_extend.utils.tracing import traced_tool

from .types import GetTaskType, Tool


class TransferTool(Tool):
    def __init__(
        self,
        *,
        name: str,
        description: str,
        intercom: str,
        auth_token: str,
        get_task: GetTaskType,
        agent_tool: VoiceAgentTool,
    ):
        super().__init__(
            name=name,
            description=description,
            input_params=JsonSchemaObject(),
            get_task=get_task,
            agent_tool=agent_tool,
        )
        self._intercom = intercom
        self._auth_token = auth_token

    async def _transfer(self):
        task = self.get_task()
        conversation_id = task._conversation_id

        async with httpx.AsyncClient() as client:
            trasnfer_url = Config.ACEFONE_API_URL + "/v1/call/options"

            try:
                response = await client.request(
                    method="post",
                    url=trasnfer_url,
                    headers={"Authorization": self._auth_token},
                    json={
                        "type": 4,
                        "intercom": self._intercom,
                        "call_id": conversation_id,
                    },
                )
                print(response)
                if response.status_code != 200:
                    return False
                return True
            except Exception as err:
                logger.exception(f"[{conversation_id}]: Error while transfering call", err)
                return False

    @traced_tool
    async def call(self, params: FunctionCallParams):
        result = await self._transfer()
        await params.result_callback({"success": result})
