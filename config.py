import os
import sys

from dotenv import load_dotenv
from loguru import logger

# logger.remove()  # Remove default handler
# logger.add(sys.stderr, level="INFO")

logger_format = (
    "<level>(pid={extra[pid]})</level> | "
    "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
    "<level>{level: <8}</level> | "
    "<level>{message}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
)
logger.configure(extra={"pid": os.getpid()})  # Default values
logger.remove()
logger.add(sys.stdout, format=logger_format, level=os.getenv("LOG_LEVEL", "INFO"))


def skip_ssl():
    import os
    import ssl

    import certifi

    path = certifi.where()
    os.environ["SSL_CERT_FILE"] = path
    os.environ["REQUESTS_CA_BUNDLE"] = path

    ssl._create_default_https_context = lambda: ssl.create_default_context(cafile=path)


# Load .env file
load_dotenv(override=True)
skip_ssl()


class Config:
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
    SERVICE_MODE = os.getenv("SERVICE_MODE")

    SARVAM_API_KEY = os.getenv("SARVAM_API_KEY")
    ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
    DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
    GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
    OPEN_AI_KEY = os.getenv("OPEN_AI_KEY")
    MURF_API_KEY = os.getenv("MURF_API_KEY")
    OPEN_ROUTER_API_KEY = os.getenv("OPEN_ROUTER_API_KEY")
    CARTESIA_API_KEY = os.getenv("CARTESIA_API_KEY")

    ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")

    # Redis
    REDIS_CACHE_HOST = os.getenv("REDIS_CACHE_HOST")
    REDIS_CACHE_PORT = int(os.getenv("REDIS_CACHE_PORT", 6379))
    REDIS_CACHE_USERNAME = os.getenv("REDIS_CACHE_USERNAME")
    REDIS_CACHE_PASSWORD = os.getenv("REDIS_CACHE_PASSWORD")

    # Mongo DB
    MONGO_DB_MAIN_URL = os.getenv("MONGO_DB_MAIN_URL")

    # Portal config
    ACEFONE_API_URL = os.getenv("ACEFONE_API_URL")

    # Ray Config
    RAY_POOL_SIZE = int(os.getenv("RAY_POOL_SIZE", 0))
    if SERVICE_MODE != "websocket":
        RAY_POOL_SIZE = 0

    RAY_ADDRESS = os.getenv("RAY_ADDRESS")
    RAY_DASHBOARD_PORT = int(os.getenv("RAY_DASHBOARD_PORT", 8265))

    # Turn server
    TURN_SERVERS = os.getenv("TURN_SERVERS", "")
    TURN_SERVERS = [s.strip() for s in TURN_SERVERS.split(",") if s.strip()]
    TURN_SECRET = os.getenv("TURN_SECRET", "")

    LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", None)
    LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", None)
    NEW_RELIC_AGENT_ENABLED = os.getenv("NEW_RELIC_AGENT_ENABLED", None) == "true"

    # Livekit
    LIVEKIT_API_KEY = os.getenv("LIVEKIT_API_KEY", None)
    LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET", None)
    LIVEKIT_URL = os.getenv("LIVEKIT_URL", None)


if __name__ == "__main__":
    # Debug logging to verify values are loaded
    print("SARVAM_API_KEY:", Config.SARVAM_API_KEY)
    print("ELEVENLABS_API_KEY:", Config.ELEVENLABS_API_KEY)
    print("DEEPGRAM_API_KEY:", Config.DEEPGRAM_API_KEY)
    print("GOOGLE_API_KEY:", Config.GOOGLE_API_KEY)
    print("MURF_API_KEY:", Config.MURF_API_KEY)
    print("OPEN_ROUTER_API_KEY:", Config.OPEN_ROUTER_API_KEY)

    print("REDIS_CACHE_HOST:", Config.REDIS_CACHE_HOST)
    print("REDIS_CACHE_PORT:", Config.REDIS_CACHE_PORT)
    print("REDIS_CACHE_USERNAME:", Config.REDIS_CACHE_USERNAME)
    print("REDIS_CACHE_PASSWORD:", Config.REDIS_CACHE_PASSWORD)
    print("MONGO_DB_MAIN_URL:", Config.MONGO_DB_MAIN_URL)

    print("ACEFONE_API_URL:", Config.ACEFONE_API_URL)
