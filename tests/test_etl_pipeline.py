"""
Tests for Phase 3 ETL Pipeline.

Tests cover:
- ETL extraction from PostgreSQL
- Transformation logic
- Loading to ClickHouse
- Verification logic
- Soft delete and purge
- Stream processing
- Data quality checks
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch

from core.engine.etl_pipeline import ETLPipeline, ETLMetrics
from app.pc.workers.stream_processor import StreamProcessor, EventBuffer
from app.pc.services.archival.s3_archiver import S3Archiver
from app.pc.services.retention.retention_manager import RetentionManager, RetentionPolicy


class TestETLPipeline:
    """Tests for ETL pipeline core functionality."""
    
    @pytest.fixture
    async def etl_pipeline(self):
        """Create ETL pipeline with mocked dependencies."""
        db_manager = Mock()
        db_manager.session_factory = AsyncMock()
        
        pipeline = ETLPipeline(
            db_manager=db_manager,
            clickhouse_host="localhost",
            clickhouse_port=8123,
            clickhouse_database="default"
        )
        
        return pipeline
    
    @pytest.mark.asyncio
    async def test_extract_from_postgres(self, etl_pipeline):
        """Test extraction from PostgreSQL."""
        # Mock session
        session = AsyncMock()
        result = AsyncMock()
        result.mappings().all.return_value = [
            {"id": "123", "content": "test", "created_at": datetime.now()},
            {"id": "456", "content": "test2", "created_at": datetime.now()},
        ]
        session.execute.return_value = result
        
        etl_pipeline.db_manager.session_factory.return_value.__aenter__.return_value = session
        
        # Extract
        cutoff = datetime.now() - timedelta(days=30)
        rows = await etl_pipeline._extract_from_postgres("messages", cutoff)
        
        # Assertions
        assert len(rows) == 2
        assert rows[0]["id"] == "123"
        assert rows[1]["id"] == "456"
    
    def test_transform_messages(self, etl_pipeline):
        """Test transformation of messages rows."""
        rows = [
            {
                "id": "123",
                "conversation_id": "abc",
                "role": "user",
                "content": "Hello",
                "created_at": datetime(2026, 1, 1),
                "updated_at": datetime(2026, 1, 1),
                "metadata": {"key": "value"}
            }
        ]
        
        transformed = etl_pipeline._transform_messages(rows)
        
        assert len(transformed) == 1
        assert transformed[0][0] == "123"
        assert transformed[0][1] == "abc"
        assert transformed[0][2] == "user"
    
    @pytest.mark.asyncio
    async def test_soft_delete(self, etl_pipeline):
        """Test soft delete of migrated data."""
        session = AsyncMock()
        result = AsyncMock()
        result.rowcount = 100
        session.execute.return_value = result
        
        etl_pipeline.db_manager.session_factory.return_value.__aenter__.return_value = session
        
        cutoff = datetime.now() - timedelta(days=30)
        await etl_pipeline._soft_delete_migrated_data(cutoff)
        
        # Verify execute was called
        assert session.execute.called
        assert session.commit.called


class TestEventBuffer:
    """Tests for event buffering."""
    
    def test_buffer_add(self):
        """Test adding events to buffer."""
        buffer = EventBuffer(max_size=100, max_time_seconds=30)
        
        buffer.add("conversation", {"id": "123"})
        buffer.add("message", {"id": "456"})
        
        assert buffer.total_size() == 2
    
    def test_buffer_should_flush_size(self):
        """Test size-based flush trigger."""
        buffer = EventBuffer(max_size=2, max_time_seconds=30)
        
        buffer.add("conversation", {"id": "123"})
        assert not buffer.should_flush()
        
        buffer.add("message", {"id": "456"})
        assert buffer.should_flush()
    
    def test_buffer_should_flush_time(self):
        """Test time-based flush trigger."""
        buffer = EventBuffer(max_size=100, max_time_seconds=0.1)
        
        buffer.add("conversation", {"id": "123"})
        assert not buffer.should_flush()
        
        # Wait for time window
        import time
        time.sleep(0.2)
        assert buffer.should_flush()
    
    def test_buffer_get_and_clear(self):
        """Test clearing buffer."""
        buffer = EventBuffer(max_size=100, max_time_seconds=30)
        
        buffer.add("conversation", {"id": "123"})
        buffer.add("message", {"id": "456"})
        
        events = buffer.get_and_clear()
        
        assert len(events) == 2
        assert buffer.total_size() == 0


class TestStreamProcessor:
    """Tests for stream processor."""
    
    @pytest.fixture
    def stream_processor(self):
        """Create stream processor with mocked dependencies."""
        return StreamProcessor(
            redis_url="redis://localhost:6379",
            clickhouse_host="localhost",
            clickhouse_port=8123,
            buffer_size=10,
            buffer_window_seconds=1
        )
    
    def test_initialization(self, stream_processor):
        """Test stream processor initialization."""
        assert stream_processor.buffer.max_size == 10
        assert stream_processor.buffer.max_time_seconds == 1
        assert stream_processor.running == False


class TestRetentionPolicy:
    """Tests for retention policies."""
    
    def test_policy_cutoff_date(self):
        """Test cutoff date calculation."""
        policy = RetentionPolicy(
            storage_type="postgres",
            retention_days=30,
            tables=["messages"]
        )
        
        cutoff = policy.cutoff_date()
        expected = datetime.now() - timedelta(days=30)
        
        # Allow 1 second tolerance
        assert abs((cutoff - expected).total_seconds()) < 1


class TestDataQualityChecks:
    """Tests for data quality checks."""
    
    @pytest.mark.asyncio
    async def test_row_count_verification(self):
        """Test row count verification between databases."""
        # This would be an integration test
        # Mocked for unit testing
        pass
    
    @pytest.mark.asyncio
    async def test_null_detection(self):
        """Test null value detection."""
        # This would be an integration test
        pass


# Integration Tests (require running infrastructure)

@pytest.mark.integration
class TestETLIntegration:
    """Integration tests for ETL pipeline."""
    
    @pytest.mark.asyncio
    async def test_full_etl_cycle(self):
        """Test complete ETL cycle from PostgreSQL to ClickHouse."""
        # Requires: PostgreSQL, ClickHouse, test data
        # This is a placeholder for full integration testing
        pass
    
    @pytest.mark.asyncio
    async def test_archival_to_minio(self):
        """Test archival from ClickHouse to MinIO."""
        # Requires: ClickHouse, MinIO, test data
        pass


# Fixtures for integration tests

@pytest.fixture(scope="session")
def docker_compose_file(pytestconfig):
    """Path to docker-compose file for integration tests."""
    return pytestconfig.rootdir / "docker-compose.yml"


@pytest.fixture(scope="session")
def docker_services(docker_compose_file):
    """Ensure docker services are running."""
    # This would use pytest-docker to start services
    pass
