from fastapi import FastAPI
from app.pc.infrastructure.config import settings
from app.pc.infrastructure.monitoring import MetricsMiddleware, metrics_endpoint

app = FastAPI(
    title="Agent System",  # Hardcoded or from settings if available
    # openapi_url=f"{settings.API_V1_STR}/openapi.json" # commenting out as API_V1_STR might not be in my new config
)

app.add_middleware(MetricsMiddleware)

@app.get("/metrics")
def metrics():
    return metrics_endpoint(None)

@app.get("/health")
def health_check():
    return {"status": "ok", "environment": settings.ENVIRONMENT}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
