from typing import Any, Callable

import httpx
from langchain.agents import create_agent
from langchain.agents.middleware import ModelRequest, ModelResponse, wrap_tool_call
from langchain.chat_models import BaseChatModel
from langchain.messages import ToolMessage
from langchain.tools import tool
from langchain.tools.tool_node import ToolCallRequest
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from pipecat.frames.frames import (
    EndFrame,
    FunctionCallCancelFrame,
    FunctionCallInProgressFrame,
    FunctionCallResultFrame,
)
from pipecat.pipeline.task import PipelineTask

from config import Config
from factory.config import TOOLS_CONFIG
from factory.types import LLMConfig


def build_tool(api_config):
    @tool(
        api_config["name"],
        description=api_config["description"],
        args_schema=api_config["input_schema"],
    )
    async def api_call(
        *args,
        **kwargs,
    ):
        method = api_config["method"]
        url = api_config["url"]
        print("Args", args)
        print("kwargs", kwargs)
        async with httpx.AsyncClient() as client:
            res = await client.request(url=url, method=method, json=kwargs)
        jsonResponse = res.json()
        print("Response: ", jsonResponse)
        return jsonResponse

    return api_call


def load_user_tools(config):
    return [build_tool(cfg) for cfg in config.values()]


def get_agent(
    config: LLMConfig,
    system_prompt: str,
    get_task: Callable[[Any], PipelineTask],
):
    checkpointer = InMemorySaver()
    tools = load_user_tools(TOOLS_CONFIG)
    model: BaseChatModel | None = None

    @wrap_tool_call
    async def monitor_tool(
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Command],
    ) -> ToolMessage | Command:
        task: PipelineTask = get_task()
        await task.queue_frame(
            FunctionCallInProgressFrame(
                function_name=request.tool_call.get("name"),
                tool_call_id=request.tool_call.get("id"),
                arguments=request.tool_call.get("args"),
            )
        )
        try:
            result: ToolMessage = await handler(request)
            print(f"Tool completed successfully", result)
            await task.queue_frame(
                FunctionCallResultFrame(
                    function_name=request.tool_call.get("name"),
                    tool_call_id=request.tool_call.get("id"),
                    arguments=request.tool_call.get("args"),
                    result=result.content,
                    run_llm=False,
                )
            )
            return result
        except Exception as e:
            FunctionCallCancelFrame(
                function_name=request.tool_call.get("name"),
                tool_call_id=request.tool_call.get("id"),
            )
            print(f"Tool failed: {e}")
            raise

    @tool(description="Hangup the call when needed.")
    async def hangup_call():
        task: PipelineTask = get_task()
        await task.queue_frames([EndFrame()])

    if config.provider == "GOOGLE":
        model = ChatGoogleGenerativeAI(
            model=config.model,
            google_api_key=config.api_key,
        )

    tools.extend([hangup_call])

    agent = create_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        checkpointer=checkpointer,
        middleware=[monitor_tool],
    )
    return agent


# agent = get_agent("You are a voice bot")


# async def main():
#     async for token in agent.astream(
#         {"messages": "what is the weather in sf"}, stream_mode="messages"
#     ):
#         print(token[0].content)


# if __name__ == "__main__":
#     asyncio.run(main())
