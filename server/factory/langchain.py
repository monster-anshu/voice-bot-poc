import httpx
from langchain.agents import create_agent
from langchain.chat_models import BaseChatModel
from langchain.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver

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
        jsonResponse = res.text
        print("Response: ", jsonResponse)
        return jsonResponse

    return api_call


def load_user_tools(config):
    return [build_tool(cfg) for cfg in config.values()]


model = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash-lite",
    google_api_key=Config.GOOGLE_API_KEY,
)


def get_agent(
    config: LLMConfig,
    system_prompt: str,
):
    # checkpointer = InMemorySaver()
    tools = load_user_tools(TOOLS_CONFIG)
    model: BaseChatModel | None = None
    if config.provider == "GOOGLE":
        model = ChatGoogleGenerativeAI(
            model=config.model,
            google_api_key=config.api_key,
        )
    agent = create_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        # checkpointer=checkpointer,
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
