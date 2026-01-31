import logging
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
import time

logger = logging.getLogger(__name__)

class MetricsService:
    """
    Singleton-like service for Prometheus metrics.
    """
    _instance = None

    def __init__(self):
        # Define metrics
        self.request_count = Counter(
            "app_request_count", 
            "Total request count", 
            ["method", "endpoint", "status_code"]
        )
        self.request_latency = Histogram(
            "app_request_latency_seconds", 
            "Request latency", 
            ["method", "endpoint"]
        )
        self.system_info = Counter(
            "app_system_info", 
            "System info", 
            ["version"]
        )
    
    @classmethod
    def get_instance(cls):
        if not cls._instance:
            cls._instance = cls()
        return cls._instance

class MetricsMiddleware(BaseHTTPMiddleware):
    """
    Middleware to capture request metrics.
    """
    def __init__(self, app):
        super().__init__(app)
        self.metrics = MetricsService.get_instance()

    async def dispatch(self, request, call_next):
        method = request.method
        path = request.url.path
        start_time = time.time()
        
        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception as e:
            status_code = 500
            raise e
        finally:
            process_time = time.time() - start_time
            
            # Record metrics
            # Avoid high cardinality for path if using IDs in path
            self.metrics.request_count.labels(
                method=method, 
                endpoint=path, 
                status_code=status_code
            ).inc()
            
            self.metrics.request_latency.labels(
                method=method, 
                endpoint=path
            ).observe(process_time)
            
        return response

def metrics_endpoint(request):
    """Endpoint for Prometheus scraping."""
    return Response(
        generate_latest(), 
        media_type=CONTENT_TYPE_LATEST
    )
