from app.config import settings
import redis.asyncio as aioredis

class RedisClient:
    def __init__(self):
        self.redis = None
    
    async def initialize(self):
        self.redis = await aioredis.from_url(
            f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/{settings.REDIS_DB}",
            encoding="utf-8",
            decode_responses=True
        )
    
    async def set(self, key: str, value: str, ttl: int = None):
        if ttl:
            await self.redis.setex(key, ttl, value)
        else:
            await self.redis.set(key, value)
    
    async def get(self, key: str):
        return await self.redis.get(key)
    
    async def delete(self, key: str):
        await self.redis.delete(key)
    
    async def exists(self, key: str) -> bool:
        return await self.redis.exists(key) == 1
    
    async def close(self):
        if self.redis:
            await self.redis.close()

redis_client = RedisClient()