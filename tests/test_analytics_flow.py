"""
Tests para Analytics Flow - Pipeline L1 → L2 → L3

Estos tests validan que el pipeline de analytics funciona correctamente:
1. Eventos conversation.ended se emiten
2. L1 se ejecuta automáticamente
3. L2 se encola cuando hay fallos
4. L3 cron job funciona
5. Datos se guardan en ClickHouse
6. Métricas Prometheus se incrementan

Comparación con Jest:
- @pytest.mark.asyncio  → tests async (como en Jest con async/await)
- pytest.fixture        → beforeEach/beforeAll
- assert                → expect().toBe()
- mock_*                → jest.fn() / jest.mock()
"""
import pytest
import json
from datetime import datetime
from unittest.mock import AsyncMock, patch, MagicMock

# Import modules to test
from app.pc.workers.analytics import (
    on_conversation_ended,
    run_analytics_l1,
    run_analytics_l2,
    run_analytics_l3_daily
)
from app.pc.workers.processing import process_message
from core.events import EventTypes


@pytest.mark.asyncio
@pytest.mark.unit
async def test_conversation_ended_event_triggers_l1(mock_event_manager, sample_conversation_data):
    """
    Test: Evento conversation.ended dispara análisis L1 automáticamente.
    
    Similar a:
    test('conversation.ended event triggers L1', async () => {
        await onConversationEnded(data);
        expect(runAnalyticsL1).toHaveBeenCalled();
    });
    """
    # Arrange: Preparar datos
    event_message = {
        "type": EventTypes.CONVERSATION_ENDED,
        "data": sample_conversation_data
    }
    
    # Act: Ejecutar función con mock
    with patch('app.pc.workers.analytics.run_analytics_l1', new_callable=AsyncMock) as mock_l1:
        await on_conversation_ended(event_message)
        
        # Assert: Verificar que L1 fue llamado
        mock_l1.assert_called_once()
        call_args = mock_l1.call_args[1]  # keyword arguments
        assert call_args["conversation_id"] == sample_conversation_data["conversation_id"]
        assert call_args["user_id"] == sample_conversation_data["user_id"]


@pytest.mark.asyncio
@pytest.mark.unit
async def test_l1_saves_to_clickhouse(mock_clickhouse, sample_conversation_data, sample_analytics_l1_result):
    """
    Test: L1 guarda resultados en ClickHouse.
    
    Verifica que después de ejecutar L1, se hace INSERT a ClickHouse.
    """
    # Mock del analytics_service.analyze_l1
    with patch('app.pc.workers.analytics.analytics_service.analyze_l1', 
               new_callable=AsyncMock, return_value=sample_analytics_l1_result):
        with patch('app.pc.workers.analytics.clickhouse_service', mock_clickhouse):
            
            # Act
            await run_analytics_l1(
                ctx={},
                conversation_id=sample_conversation_data["conversation_id"],
                user_id=sample_conversation_data["user_id"],
                duration=sample_conversation_data["duration"],
                conversation_log=sample_conversation_data["conversation_log"],
                success=sample_conversation_data["success"],
                message_count=sample_conversation_data["message_count"]
            )
            
            # Assert: Verificar que se conectó y ejecutó INSERT
            mock_clickhouse.connect.assert_called_once()
            mock_clickhouse.execute.assert_called_once()
            
            # Verificar que el query es INSERT
            call_args = mock_clickhouse.execute.call_args
            query = call_args[0][0]
            assert "INSERT INTO" in query
            assert "analytics_basic" in query


@pytest.mark.asyncio
@pytest.mark.unit
async def test_l1_triggers_l2_on_failure(mock_clickhouse, sample_conversation_data):
    """
    Test: L1 dispara L2 cuando detecta fallo o sentimiento negativo.
    """
    # Mock L1 result con fallo
    failed_l1_result = {
        "sentiment": "negative",
        "confidence": 0.60,
        "success": False,
        "issues": ["User frustrated"],
        "requires_deep_analysis": True
    }
    
    with patch('app.pc.workers.analytics.analytics_service.analyze_l1',
               new_callable=AsyncMock, return_value=failed_l1_result):
        with patch('app.pc.workers.analytics.clickhouse_service', mock_clickhouse):
            with patch('app.pc.workers.analytics.run_analytics_l2', new_callable=AsyncMock) as mock_l2:
                
                # Act
                await run_analytics_l1(
                    ctx={},
                    conversation_id=sample_conversation_data["conversation_id"],
                    user_id=sample_conversation_data["user_id"],
                    duration=sample_conversation_data["duration"],
                    conversation_log=sample_conversation_data["conversation_log"],
                    success=False,  # Fallo
                    message_count=sample_conversation_data["message_count"]
                )
                
                # Assert: L2 debe ser llamado
                mock_l2.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.unit
async def test_l1_does_not_trigger_l2_on_success(mock_clickhouse, sample_conversation_data, sample_analytics_l1_result):
    """
    Test: L1 NO dispara L2 cuando la conversación es exitosa.
    """
    with patch('app.pc.workers.analytics.analytics_service.analyze_l1',
               new_callable=AsyncMock, return_value=sample_analytics_l1_result):
        with patch('app.pc.workers.analytics.clickhouse_service', mock_clickhouse):
            with patch('app.pc.workers.analytics.run_analytics_l2', new_callable=AsyncMock) as mock_l2:
                
                # Act
                await run_analytics_l1(
                    ctx={},
                    conversation_id=sample_conversation_data["conversation_id"],
                    user_id=sample_conversation_data["user_id"],
                    duration=sample_conversation_data["duration"],
                    conversation_log=sample_conversation_data["conversation_log"],
                    success=True,  # Éxito
                    message_count=sample_conversation_data["message_count"]
                )
                
                # Assert: L2 NO debe ser llamado
                mock_l2.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.unit
async def test_l2_saves_deep_analysis(mock_clickhouse, sample_conversation_data, sample_analytics_l2_result):
    """
    Test: L2 guarda análisis profundo en analytics_deep.
    """
    with patch('app.pc.workers.analytics.analytics_service.analyze_l2',
               new_callable=AsyncMock, return_value=sample_analytics_l2_result):
        with patch('app.pc.workers.analytics.clickhouse_service', mock_clickhouse):
            
            # Act
            await run_analytics_l2(
                ctx={},
                conversation_log=sample_conversation_data["conversation_log"],
                conversation_id=sample_conversation_data["conversation_id"],
                user_id=sample_conversation_data["user_id"]
            )
            
            # Assert
            mock_clickhouse.execute.assert_called_once()
            call_args = mock_clickhouse.execute.call_args
            query = call_args[0][0]
            assert "analytics_deep" in query


@pytest.mark.asyncio
@pytest.mark.integration
async def test_l3_daily_aggregation(mock_clickhouse):
    """
    Test: L3 agrega datos diarios correctamente.
    """
    # Mock ClickHouse fetch to return aggregated data
    mock_data = [(100, 45.5, 85, ['positive', 'neutral'], [['issue1'], ['issue2']])]
    mock_clickhouse.fetch = AsyncMock(return_value=mock_data)
    
    with patch('app.pc.workers.analytics.analytics_service.detect_patterns',
               new_callable=AsyncMock, return_value={"trends": ["improving"], "common_issues": []}):
        with patch('app.pc.workers.analytics.clickhouse_service', mock_clickhouse):
            
            # Act
            await run_analytics_l3_daily(ctx={})
            
            # Assert: Debe hacer fetch y luego execute (INSERT)
            assert mock_clickhouse.fetch.call_count >= 1
            assert mock_clickhouse.execute.call_count >= 1


@pytest.mark.asyncio
@pytest.mark.integration
async def test_processing_worker_emits_event(mock_event_manager):
    """
    Test: Worker de procesamiento emite evento conversation.ended.
    """
    with patch('app.pc.workers.processing.event_manager', mock_event_manager):
        with patch('app.pc.workers.processing.AgentRegistry.get') as mock_registry:
            # Mock agent
            mock_agent = MagicMock()
            mock_agent.process_message = AsyncMock(return_value="Reserva confirmada")
            mock_registry.return_value = mock_agent
            
            # Act
            payload = {
                "message_id": "test_msg",
                "content": "Quiero una reserva",
                "sender_id": "user123"
            }
            
            await process_message(ctx={}, payload=payload)
            
            # Assert: Evento debe ser emitido
            mock_event_manager.publish.assert_called_once()
            call_args = mock_event_manager.publish.call_args[1]
            assert call_args["channel"] == "analytics"
            assert call_args["event_type"] == EventTypes.CONVERSATION_ENDED


@pytest.mark.asyncio
@pytest.mark.e2e
@pytest.mark.slow
async def test_full_analytics_pipeline():
    """
    Test E2E: Pipeline completo desde evento hasta guardado.
    
    Este es un test de integración que valida todo el flujo.
    Requiere servicios reales (marcar como @pytest.mark.slow).
    """
    # Este test requeriría servicios reales corriendo
    # Por ahora, documentamos la estructura
    
    # 1. Emitir evento
    # 2. Esperar que L1 se ejecute
    # 3. Verificar datos en ClickHouse
    # 4. Si hay fallo, verificar que L2 se ejecutó
    # 5. Verificar métricas Prometheus
    
    pytest.skip("E2E test requires running services")


# Tests adicionales sugeridos
@pytest.mark.unit
def test_sample_conversation_data_fixture(sample_conversation_data):
    """
    Test: Validar que los fixtures funcionan correctamente.
    
    Ejemplo de cómo usar fixtures (similar a mocks en Jest).
    """
    assert sample_conversation_data["user_id"] == "test_user_123"
    assert sample_conversation_data["success"] is True
    assert sample_conversation_data["duration"] > 0


@pytest.mark.asyncio
@pytest.mark.unit
async def test_mock_redis_fixture(mock_redis):
    """
    Test: Validar que el mock de Redis funciona.
    """
    await mock_redis.set("test_key", "test_value")
    mock_redis.set.assert_called_once_with("test_key", "test_value")


# Ejecutar tests:
# pytest tests/test_analytics_flow.py -v                    # Todos
# pytest tests/test_analytics_flow.py -v -m unit            # Solo unitarios
# pytest tests/test_analytics_flow.py -v -m integration     # Solo integración
# pytest tests/test_analytics_flow.py -v -k "test_l1"       # Solo tests con "test_l1" en el nombre
