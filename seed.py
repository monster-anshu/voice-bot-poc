import asyncio

from db.mongo.connection import init_db
from db.mongo.voice_agent import VoiceAgent


async def seed():
    # MongoDB connection
    await init_db()
    print("Connected to MongoDB")

    # Create a new bot config
    voice_agents = [
        VoiceAgent(
            llm=VoiceAgent.LLMConfig(
                provider="google",
                model="gemini-2.5-flash-lite",
                max_tokens=200,
                temperature=0.7,
                system_prompt="Respond like a helpful AI assistant.",
            ),
            tts=VoiceAgent.TTSConfig(
                provider="sarvam",
                model="bulbul:v2",
                voice_id="hitesh",
            ),
            stt=VoiceAgent.STTConfig(
                provider="sarvam",
                model="saarika:v2.5",
                language="hi",
            ),
            tools=[],
            pre_def_func=VoiceAgent.PreDefinedFunctionConfig(end_call=True),
        ),
        VoiceAgent(
            llm=VoiceAgent.LLMConfig(
                provider="openai",
                model="gpt-5-mini",
                max_tokens=200,
                temperature=0.7,
                system_prompt="Respond like a helpful AI assistant.",
            ),
            tts=VoiceAgent.TTSConfig(
                provider="murf",
                model="FALCON",
                voice_id="Matthew",
            ),
            stt=VoiceAgent.STTConfig(
                provider="elevenlabs",
                model="scribe_v2_realtime",
            ),
            tools=[],
            pre_def_func=VoiceAgent.PreDefinedFunctionConfig(end_call=True),
        ),
    ]

    await VoiceAgent.insert_many(voice_agents)
    # Insert to DB

    print("🎉 Sample Voice Bot config inserted successfully!")


if __name__ == "__main__":
    asyncio.run(seed())
