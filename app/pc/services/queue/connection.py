import os
from arq.connections import RedisSettings

def get_redis_settings() -> RedisSettings:
    """
    Parses the REDIS_QUEUE_URL from environment variables and returns
    an arq RedisSettings object.
    """
    redis_url = os.getenv("REDIS_QUEUE_URL", "redis://localhost:6379/1")
    
    # Simple parsing logic assuming standard redis url format: redis://host:port/alp
    # For more complex parsing, libraries like redis-py's from_url can be used internally 
    # but arq expects specific args.
    
    # Easier approach: Let arq parse it if supported or manual parse
    # arq RedisSettings definition: host, port, database, password, etc.
    
    # We will use a helper to parse the URL since RedisSettings prefers components
    from urllib.parse import urlparse
    parsed = urlparse(redis_url)
    
    return RedisSettings(
        host=parsed.hostname or "localhost",
        port=parsed.port or 6379,
        database=int(parsed.path.lstrip("/")) if parsed.path else 1,
        password=parsed.password,
        ssl=parsed.scheme == "rediss"
    )

async def create_pool():
    """
    Helper to create a raw redis pool if needed outside arq context
    """
    from arq.connections import create_pool as arq_create_pool
    return await arq_create_pool(get_redis_settings())
