import redis.asyncio as redis

from config import Config

# Connection pool for efficient connection reuse across calls
_redis_pool: redis.ConnectionPool | None = None


def get_redis_pool() -> redis.ConnectionPool:
    """Get or create the Redis connection pool."""
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = redis.ConnectionPool(
            host=Config.REDIS_CACHE_HOST,
            port=Config.REDIS_CACHE_PORT,
            username=Config.REDIS_CACHE_USERNAME,
            password=Config.REDIS_CACHE_PASSWORD,
            max_connections=50,  # Max connections per worker process
            decode_responses=True,
            socket_timeout=5.0,
            socket_connect_timeout=5.0,
            retry_on_timeout=True,
        )
    return _redis_pool


def get_redis_client() -> redis.Redis:
    """Get a Redis client using the connection pool."""
    return redis.Redis(connection_pool=get_redis_pool())


# Backwards compatible alias
redisClient = get_redis_client()
