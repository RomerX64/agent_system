from fastapi import FastAPI
from app.pc.infrastructure.config import settings
from app.pc.infrastructure.monitoring import MetricsMiddleware, metrics_endpoint
from app.pc.infrastructure.logging_config import setup_logging

# Initialize structured logging immediately
setup_logging()

app = FastAPI(
    title="Agent System",  # Hardcoded or from settings if available
    # openapi_url=f"{settings.API_V1_STR}/openapi.json" # commenting out as API_V1_STR might not be in my new config
)

# API v1 Routers
from app.pc.api.v1.ingress.router import router as ingress_router
app.include_router(ingress_router, prefix="/api/v1")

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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
