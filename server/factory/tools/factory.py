from db.mongo.voice_agent import VoiceAgent
from db.mongo.voice_agent_tool import VoiceAgentTool

from .api_tool import ApiTool
from .hangup_tool import HangupTool
from .transfer_tool import TransferTool
from .types import GetTaskType, Tool, ToolTypes


def create_tool(
    item: VoiceAgentTool,
    get_task: GetTaskType,
) -> Tool | None:
    match item.type:
        case ToolTypes.API_REQUEST:
            return ApiTool(
                name=item.name,
                description=item.description,
                input_params=item.request_body,
                api_config=ApiTool.ConfigModel(
                    headers=item.request_headers,
                    method=item.method,
                    url=item.url,
                ),
                get_task=get_task,
            )

        case ToolTypes.TRANSFER_CALL:
            return TransferTool(
                name=item.name,
                description=item.description,
                intercom=item.destination,
                auth_token=item.request_headers.get("authorization") or "",
                get_task=get_task,
            )

        case ToolTypes.HANGUP_CALL:
            return HangupTool(
                name=item.name,
                description=item.description,
                get_task=get_task,
            )

        case _:
            return None


def create_tools(
    tool_definations: list[VoiceAgentTool],
    get_task: GetTaskType,
    predefine_func: VoiceAgent.PreDefinedFunctionConfig = VoiceAgent.PreDefinedFunctionConfig(),
):
    tools: list[Tool] = []
    if predefine_func.end_call:
        hangup_tool = HangupTool(
            name="hangup_call",
            description="Hangs up the active call and stops any further call processing.",
            get_task=get_task,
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
        tool = create_tool(item, get_task)
        if tool:
            tools.append(tool)

    return tools
