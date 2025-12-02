import asyncio

from factory.langchain import get_agent
from factory.llm import LLMConfig, gemini_llm
import json

agent = get_agent(
    config=gemini_llm,
    system_prompt="You are a voice bot",
    get_task=None,
)


async def main():
    config = {"configurable": {"thread_id": "TEST"}}

    async for tokens in agent.astream(
        {"messages": "what is the weather in delhi"},
        config=config,
        stream_mode="messages",
    ):
        print(tokens)
        # for token in tokens:
        #     print(token)


if __name__ == "__main__":
    asyncio.run(main())
