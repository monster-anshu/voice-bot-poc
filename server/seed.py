import asyncio

from db.mongo.connection import init_db
from db.mongo.voice_agent import (
    LLMConfig,
    PreDefinedFunctionConfig,
    STTConfig,
    TTSConfig,
    VoiceAgent,
)


async def seed():
    # MongoDB connection
    await init_db()
    print("Connected to MongoDB")

    # Create a new bot config
    bot_config = VoiceAgent(
        llm=LLMConfig(
            provider="google",
            model="gemini-2.5-flash-lite",
            max_tokens=200,
            temperature=0.7,
            system_prompt="Respond like a helpful AI assistant.",
        ),
        tts=TTSConfig(provider="sarvam", model="bulbul:v2", voice_id="hitesh",),
        stt=STTConfig(provider="sarvam", model="saarika:v2.5", language="hi"),
        tools=[],
        pre_def_func=PreDefinedFunctionConfig(end_call=True),
    )

    # Insert to DB
    await bot_config.insert()

    print("🎉 Sample Voice Bot config inserted successfully!")


if __name__ == "__main__":
    asyncio.run(seed())
