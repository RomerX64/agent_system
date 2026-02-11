from fastapi import FastAPI
from app.pc.infrastructure.config import settings
from app.pc.infrastructure.monitoring import MetricsMiddleware, metrics_endpoint
from app.pc.infrastructure.logging_config import setup_logging

# Initialize structured logging immediately
setup_logging()

from contextlib import asynccontextmanager
from app.pc.services.queue.connection import create_pool
from app.pc.infrastructure.database import Base, DatabaseManager, engine
from app.pc.infrastructure.config import settings
import app.client.graph # Register Client Agents

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    app.state.arq_pool = await create_pool()

    # Initialize Database (Create tables if not exist - simplified for Ref Impl)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield

    # Shutdown
    await app.state.arq_pool.close()

app = FastAPI(
    title="Agent System",
    lifespan=lifespan
    # openapi_url=f"{settings.API_V1_STR}/openapi.json" # commenting out as API_V1_STR might not be in my new config
)

# API v1 Routers
from app.pc.api.v1.ingress.router import router as ingress_router
from app.pc.api.v1.reservations.router import router as reservations_router
from app.pc.api.v1.products.router import router as products_router
from app.pc.api.v1.embeddings.router import router as embeddings_router
from app.pc.api.v1.voice.router import router as voice_router

app.include_router(ingress_router, prefix="/api/v1")
app.include_router(reservations_router, prefix="/api/v1")
app.include_router(products_router, prefix="/api/v1")
app.include_router(embeddings_router, prefix="/api/v1")
app.include_router(voice_router, prefix="/api/v1")

app.add_middleware(MetricsMiddleware)

@app.get("/metrics")
def metrics():
    return metrics_endpoint(None)

@app.get("/health")
def health_check():
    return {"status": "ok", "environment": settings.ENVIRONMENT}

from app.pc.services.security.rate_limiter import init_rate_limiter

@app.on_event("startup")
async def startup():
    await init_rate_limiter()
    # Note: Arq pool and DB init moved to lifespan, but rate limiter likely needs to stay here
    # or be moved to lifespan as well if it supports it. Keeping it here for now.

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
