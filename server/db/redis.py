from config import Config

Config()

import redis.asyncio as redis

redisClient = redis.Redis(
    host=Config.REDIS_CACHE_HOST,
    port=Config.REDIS_CACHE_PORT,
    username=Config.REDIS_CACHE_USERNAME,
    password=Config.REDIS_CACHE_PASSWORD,
    decode_responses=True,
)
