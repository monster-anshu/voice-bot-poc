from .api_tool import ApiTool
from .hangup_tool import HangupTool
from .static_tools import TOOLS_CONFIG
from .types import GetTaskType, Tool


def create_tools(
    get_task: GetTaskType,
):
    tools: list[Tool] = []
    hangup_tool = HangupTool(name="hangup_call", description="Hangup the call.", get_task=get_task)
    tools.append(hangup_tool)
    for _, item in TOOLS_CONFIG.items():
        tool: Tool | None = None

        if item["type"] == "API_REQUEST":
            tool = ApiTool(
                name=item["name"],
                description=item["description"],
                input_params=item["input_schema"],
                api_config=ApiTool.ConfigModel(headers={}, method=item["method"], url=item["url"]),
                get_task=get_task,
            )

        if tool:
            tools.append(tool)

    return tools
