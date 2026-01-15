from db.mongo.voice_agent import VoiceAgent
from db.mongo.voice_agent_tool import VoiceAgentTool
from pipecat_extend.frame.conversation import ConversationInfoFrame

from .api_tool import ApiTool
from .hangup_tool import HangupTool
from .transfer_tool import TransferTool
from .types import GetTaskType, Tool, ToolTypes


def create_tool(
    item: VoiceAgentTool,
    get_task: GetTaskType,
    conversation_frame: ConversationInfoFrame,
) -> Tool | None:
    permissions = conversation_frame.permissions

    match item.type:
        case ToolTypes.API_REQUEST:
            return ApiTool(
                name=item.name,
                description=item.description,
                input_params=item.request_body,
                api_config=ApiTool.ConfigModel(
                    headers=item.request_headers or {},
                    method=item.method,
                    url=item.url,
                ),
                get_task=get_task,
                agent_tool=item,
            )

        case ToolTypes.TRANSFER_CALL:
            if not permissions.transfer_tool:
                return None

            auth_token = (
                item.request_headers.get("authorization", "") if item.request_headers else ""
            )

            return TransferTool(
                name=item.name,
                description=item.description,
                intercom=item.destination,
                auth_token=auth_token,
                get_task=get_task,
                agent_tool=item,
            )

        case ToolTypes.HANGUP_CALL:
            return HangupTool(
                name=item.name,
                description=item.description,
                get_task=get_task,
                agent_tool=item,
            )

        case _:
            return None


def create_tools(
    tool_definations: list[VoiceAgentTool],
    get_task: GetTaskType,
    predefine_func: VoiceAgent.PreDefinedFunctionConfig = VoiceAgent.PreDefinedFunctionConfig(),
    conversation_frame: ConversationInfoFrame | None = None,
):
    tools: list[Tool] = []
    if predefine_func.end_call:
        hangup_tool = HangupTool(
            name="hangup_call",
            description="Hangs up the active call and stops any further call processing.",
            get_task=get_task,
            agent_tool=None,
        )
        tools.append(hangup_tool)

    # context_tool = ContextUpdateTool(
    #     name="update_context",
    #     description="All context updates for this turn MUST be included in this single object.",
    #     get_task=get_task,
    #     input_params=context_schema,
    # )
    # tools.append(context_tool)

    for item in tool_definations:
        tool = create_tool(
            item,
            get_task,
            conversation_frame,
        )
        if tool:
            tools.append(tool)

    return tools
