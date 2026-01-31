from fastapi import Request
from arq.connections import ArqRedis

def get_queue_pool(request: Request) -> ArqRedis:
    """
    FastAPI dependency to get the Arq Redis pool from app state.
    """
    return request.app.state.arq_pool
