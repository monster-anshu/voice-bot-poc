from .api_tool import ApiTool
from .context import ContextUpdateTool
from .hangup_tool import HangupTool
from .static_tools import TOOLS_CONFIG
from .transfer_tool import TransferTool
from .types import GetTaskType, Tool, ToolTypes


def create_tools(
    get_task: GetTaskType,
):
    tools: list[Tool] = []
    hangup_tool = HangupTool(
        name="hangup_call",
        description="Hang up the active call.",
        get_task=get_task,
    )
    # context_tool = ContextUpdateTool(
    #     name="update_context",
    #     description="All context updates for this turn MUST be included in this single object.",
    #     get_task=get_task,
    #     input_params=context_schema,
    # )

    tools.append(hangup_tool)
    # tools.append(context_tool)

    for _, item in TOOLS_CONFIG.items():
        tool: Tool | None = None

        if item["type"] == ToolTypes.API_REQUEST:
            tool = ApiTool(
                name=item["name"],
                description=item["description"],
                input_params=item["input_schema"],
                api_config=ApiTool.ConfigModel(headers={}, method=item["method"], url=item["url"]),
                get_task=get_task,
            )

        if item["type"] == ToolTypes.TRANSFER_CALL:
            tool = TransferTool(
                name=item["name"],
                description=item["description"],
                intercom=item["intercom"],
                auth_token=item["auth_token"],
                get_task=get_task,
            )

        if tool:
            tools.append(tool)

    return tools
