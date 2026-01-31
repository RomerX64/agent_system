from fastapi import Request
from fastapi_limiter import FastAPILimiter
from fastapi_limiter.depends import RateLimiter
from app.pc.infrastructure.cache.redis import redis_client

async def init_rate_limiter():
    """Inicializa el Rate Limiter con la conexión a Redis."""
    await FastAPILimiter.init(redis_client)

def get_rate_limit(times: int = 10, seconds: int = 60):
    """
    Dependency factor para rate limiting.
    Uso: Depends(get_rate_limit(times=5, seconds=60))
    """
    return RateLimiter(times=times, seconds=seconds)
