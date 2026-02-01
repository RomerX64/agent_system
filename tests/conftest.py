"""
Pytest Configuration and Fixtures

Este archivo define fixtures reutilizables para los tests.
Similar a beforeEach/afterEach en Jest pero más poderoso.
"""
import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
import redis.asyncio as redis

# Pytest-asyncio configuration
pytest_plugins = ('pytest_asyncio',)


@pytest.fixture(scope="session")
def event_loop():
    """
    Create event loop for async tests.
    Similar a configurar el entorno async en Jest.
    """
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def mock_redis():
    """
    Mock de Redis para tests.
    Evita necesitar Redis real en tests unitarios.
    
    Uso:
        async def test_algo(mock_redis):
            await mock_redis.set("key", "value")
    """
    redis_mock = AsyncMock(spec=redis.Redis)
    redis_mock.get = AsyncMock(return_value=None)
    redis_mock.set = AsyncMock(return_value=True)
    redis_mock.setex = AsyncMock(return_value=True)
    redis_mock.keys = AsyncMock(return_value=[])
    redis_mock.publish = AsyncMock(return_value=1)
    
    return redis_mock


@pytest.fixture
async def mock_clickhouse():
    """
    Mock de ClickHouse para tests.
    
    Uso:
        async def test_query(mock_clickhouse):
            result = await mock_clickhouse.fetch("SELECT 1")
    """
    from app.pc.infrastructure.analytics import AnalyticsService
    
    clickhouse_mock = AsyncMock(spec=AnalyticsService)
    clickhouse_mock.connect = AsyncMock()
    clickhouse_mock.close = AsyncMock()
    clickhouse_mock.execute = AsyncMock()
    clickhouse_mock.fetch = AsyncMock(return_value=[])
    
    return clickhouse_mock


@pytest.fixture
def mock_event_manager():
    """
    Mock de EventManager para tests.
    
    Uso:
        def test_event(mock_event_manager):
            await mock_event_manager.publish(...)
    """
    from core.events import EventManager
    
    event_manager_mock = AsyncMock(spec=EventManager)
    event_manager_mock.publish = AsyncMock()
    event_manager_mock.close = AsyncMock()
    
    return event_manager_mock


@pytest.fixture
def sample_conversation_data():
    """
    Datos de conversación de ejemplo para tests.
    Similar a mocks/fixtures de datos en Jest.
    
    Uso:
        def test_analytics(sample_conversation_data):
            assert sample_conversation_data["success"] == True
    """
    return {
        "user_id": "test_user_123",
        "conversation_id": "conv_123",
        "duration": 45.5,
        "conversation_log": '{"messages": [{"role": "user", "content": "Hola"}]}',
        "success": True,
        "message_id": "msg_123",
        "message_count": 2
    }


@pytest.fixture
def sample_analytics_l1_result():
    """
    Resultado de análisis L1 de ejemplo.
    """
    return {
        "sentiment": "positive",
        "confidence": 0.85,
        "success": True,
        "issues": [],
        "requires_deep_analysis": False
    }


@pytest.fixture
def sample_analytics_l2_result():
    """
    Resultado de análisis L2 de ejemplo.
    """
    return {
        "quality_score": 0.88,
        "coherence": 0.90,
        "completeness": 0.85,
        "relevance": 0.87,
        "issues": ["Minor unclear response"],
        "recommendations": ["Clarify confirmation steps"],
        "performance": {"response_time": "good"},
        "summary": "Overall good conversation"
    }


# Pytest markers para categorizar tests
def pytest_configure(config):
    """
    Define custom markers.
    Similar a describe/it groups en Jest.
    
    Uso:
        @pytest.mark.unit
        def test_algo():
            pass
        
        # Ejecutar solo tests unitarios:
        # pytest -m unit
    """
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "e2e: End-to-end tests")
    config.addinivalue_line("markers", "slow: Slow running tests")
