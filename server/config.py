import os

from dotenv import load_dotenv

# Load .env file
load_dotenv(override=True)


class Config:
    # Cartesia (STT/TTS)
    CARTESIA_API_KEY = os.getenv("CARTESIA_API_KEY")
    CARTESIA_VOICE_ID = os.getenv("CARTESIA_VOICE_ID")

    # Sarvam (STT/TTS)
    SARVAM_API_KEY = os.getenv("SARVAM_API_KEY")

    # ElevenLabs (STT/TTS)
    ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")

    # Deepgram (STT/TTS)
    DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
    DEEPGRAM_VOICE_ID = os.getenv("DEEPGRAM_VOICE_ID")

    # Google (STT/LLM/TTS/Realtime)
    GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
    GOOGLE_MODEL = os.getenv("GOOGLE_MODEL")

    # Open AI 
    OPEN_AI_KEY = os.getenv("OPEN_AI_KEY")

    # Redis
    REDIS_CACHE_HOST = os.getenv("REDIS_CACHE_HOST")
    REDIS_CACHE_PORT = int(os.getenv("REDIS_CACHE_PORT", 6379))
    REDIS_CACHE_USERNAME = os.getenv("REDIS_CACHE_USERNAME")
    REDIS_CACHE_PASSWORD = os.getenv("REDIS_CACHE_PASSWORD")

    # Mongo DB
    MONGO_DB_MAIN_URL = os.getenv("MONGO_DB_MAIN_URL")


if __name__ == "__main__":
    # Debug logging to verify values are loaded
    print("CARTESIA_API_KEY:", Config.CARTESIA_API_KEY)
    print("CARTESIA_VOICE_ID:", Config.CARTESIA_VOICE_ID)
    print("SARVAM_API_KEY:", Config.SARVAM_API_KEY)
    print("ELEVENLABS_API_KEY:", Config.ELEVENLABS_API_KEY)
    print("DEEPGRAM_API_KEY:", Config.DEEPGRAM_API_KEY)
    print("DEEPGRAM_VOICE_ID:", Config.DEEPGRAM_VOICE_ID)
    print("GOOGLE_API_KEY:", Config.GOOGLE_API_KEY)
    print("GOOGLE_MODEL:", Config.GOOGLE_MODEL)
    print("REDIS_CACHE_HOST:", Config.REDIS_CACHE_HOST)
    print("REDIS_CACHE_PORT:", Config.REDIS_CACHE_PORT)
    print("REDIS_CACHE_USERNAME:", Config.REDIS_CACHE_USERNAME)
    print("REDIS_CACHE_PASSWORD:", Config.REDIS_CACHE_PASSWORD)
    print("MONGO_DB_MAIN_URL:", Config.MONGO_DB_MAIN_URL)
