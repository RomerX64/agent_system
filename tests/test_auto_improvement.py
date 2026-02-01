"""
Tests para Auto-Improvement - Prompt Optimizer y Threshold Tuner

Valida que el motor de auto-mejora funciona correctamente:
1. Detección de necesidad de optimización
2. Generación de variantes de prompts con GPT-4
3. A/B testing (80/20 split)
4. Threshold tuning con análisis ROC
5. Guardado de configuraciones
"""
import pytest
import json
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime

from app.pc.services.auto_improvement.prompt_optimizer import PromptOptimizer
from app.pc.services.auto_improvement.threshold_tuner import ThresholdTuner


@pytest.mark.asyncio
@pytest.mark.unit
async def test_should_optimize_with_low_success_rate(mock_redis, mock_clickhouse):
    """
    Test: Sistema detecta cuando un agente necesita optimización.
    
    Condiciones:
    - >= 200 conversaciones
    - Success rate < 80%
    """
    # Mock ClickHouse data: 250 conversaciones, 70% éxito
    mock_clickhouse.fetch = AsyncMock(return_value=[
        (250, 175, 45.5, [['issue1'], ['issue2']])  # total, successes, avg_duration, issues
    ])
    
    optimizer = PromptOptimizer()
    optimizer.redis_client = mock_redis
    optimizer.clickhouse = mock_clickhouse
    
    # Act
    should_opt, perf_data = await optimizer.should_optimize("restaurant_agent")
    
    # Assert
    assert should_opt is True
    assert perf_data["total_conversations"] == 250
    assert perf_data["success_rate"] == 0.7  # 175/250


@pytest.mark.asyncio
@pytest.mark.unit
async def test_should_not_optimize_with_high_success_rate(mock_redis, mock_clickhouse):
    """
    Test: Sistema NO optimiza cuando el agente funciona bien.
    """
    # Mock: 300 conversaciones, 90% éxito
    mock_clickhouse.fetch = AsyncMock(return_value=[
        (300, 270, 40.0, [])
    ])
    
    optimizer = PromptOptimizer()
    optimizer.redis_client = mock_redis
    optimizer.clickhouse = mock_clickhouse
    
    # Act
    should_opt, perf_data = await optimizer.should_optimize("restaurant_agent")
    
    # Assert
    assert should_opt is False
    assert perf_data["success_rate"] == 0.9


@pytest.mark.asyncio
@pytest.mark.unit
async def test_should_not_optimize_with_insufficient_data(mock_redis, mock_clickhouse):
    """
    Test: Sistema NO optimiza con menos de 200 conversaciones.
    """
    # Mock: Solo 150 conversaciones
    mock_clickhouse.fetch = AsyncMock(return_value=[
        (150, 100, 42.0, [])
    ])
    
    optimizer = PromptOptimizer()
    optimizer.redis_client = mock_redis
    optimizer.clickhouse = mock_clickhouse
    
    # Act
    should_opt, perf_data = await optimizer.should_optimize("restaurant_agent")
    
    # Assert
    assert should_opt is False
    assert perf_data["total_conversations"] == 150


@pytest.mark.asyncio
@pytest.mark.unit
async def test_generate_prompt_variant_calls_gpt4():
    """
    Test: Generación de variante de prompt usa GPT-4.
    """
    current_prompt = "Eres un asistente de reservas de restaurante."
    perf_data = {
        "success_rate": 0.75,
        "total_conversations": 250,
        "common_issues": [{"issue": "Confusion about dates", "count": 50}]
    }
    
    # Mock OpenAI response
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = "Improved prompt with better date handling"
    
    with patch('app.pc.services.auto_improvement.prompt_optimizer.openai_client') as mock_openai:
        mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)
        
        optimizer = PromptOptimizer()
        
        # Act
        variant = await optimizer.generate_prompt_variant(current_prompt, perf_data)
        
        # Assert
        assert "Improved prompt" in variant
        mock_openai.chat.completions.create.assert_called_once()
        call_args = mock_openai.chat.completions.create.call_args[1]
        assert call_args["model"] == "gpt-4"


@pytest.mark.asyncio
@pytest.mark.unit
async def test_ab_test_configuration_saved_to_redis(mock_redis, mock_clickhouse):
    """
    Test: Configuración de A/B test se guarda en Redis.
    """
    optimizer = PromptOptimizer()
    optimizer.redis_client = mock_redis
    optimizer.clickhouse = mock_clickhouse
    
    # Mock agent registry
    with patch('app.pc.services.auto_improvement.prompt_optimizer.AgentRegistry.get') as mock_registry:
        mock_agent = MagicMock()
        mock_agent.system_prompt = "Current prompt"
        mock_registry.return_value = mock_agent
        
        # Act
        test_id = await optimizer.start_ab_test("restaurant_agent", "New improved prompt")
        
        # Assert
        assert test_id.startswith("ab_test_restaurant_agent_")
        mock_redis.setex.assert_called_once()
        
        # Verificar contenido guardado
        call_args = mock_redis.setex.call_args[0]
        test_config_json = call_args[2]
        test_config = json.loads(test_config_json)
        
        assert test_config["agent_name"] == "restaurant_agent"
        assert test_config["variant_a"] == "Current prompt"
        assert test_config["variant_b"] == "New improved prompt"
        assert test_config["traffic_split"] == {"A": 0.8, "B": 0.2}


@pytest.mark.asyncio
@pytest.mark.unit
async def test_get_prompt_uses_consistent_hashing(mock_redis, mock_clickhouse):
    """
    Test: A/B testing usa hashing consistente por user_id.
    
    El mismo usuario siempre debe ver la misma variante.
    """
    optimizer = PromptOptimizer()
    optimizer.redis_client = mock_redis
    
    # Mock active A/B test in Redis
    test_config = {
        "test_id": "ab_test_restaurant_agent_20260201",
        "agent_name": "restaurant_agent",
        "variant_a": "Prompt A",
        "variant_b": "Prompt B",
        "status": "active"
    }
    
    mock_redis.keys = AsyncMock(return_value=[b"ab_test:ab_test_restaurant_agent_20260201"])
    mock_redis.get = AsyncMock(return_value=json.dumps(test_config))
    
    # Act: Same user should get same variant
    prompt1, variant1 = await optimizer.get_prompt_for_request("restaurant_agent", "user123")
    prompt2, variant2 = await optimizer.get_prompt_for_request("restaurant_agent", "user123")
    
    # Assert
    assert variant1 == variant2  # Consistencia
    assert prompt1 == prompt2


@pytest.mark.asyncio
@pytest.mark.unit
async def test_threshold_tuner_calculates_roc_metrics():
    """
    Test: Threshold tuner calcula métricas ROC correctamente.
    """
    tuner = ThresholdTuner()
    
    # Datos simulados: confidence scores y outcomes
    confidence_scores = [0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3]
    actual_outcomes = [True, True, True, False, False, False, True]
    
    # Act
    metrics = tuner.calculate_roc_metrics(confidence_scores, actual_outcomes)
    
    # Assert
    assert metrics is not None
    assert "threshold" in metrics
    assert "precision" in metrics
    assert "recall" in metrics
    assert "f1_score" in metrics
    assert 0 <= metrics["f1_score"] <= 1


@pytest.mark.asyncio
@pytest.mark.unit
async def test_threshold_tuner_requires_minimum_samples(mock_clickhouse):
    """
    Test: Threshold tuner requiere mínimo 100 muestras.
    """
    # Mock: Solo 50 muestras
    mock_clickhouse.fetch = AsyncMock(return_value=[
        (0.8, True) for _ in range(50)
    ])
    
    tuner = ThresholdTuner()
    tuner.clickhouse = mock_clickhouse
    
    # Act
    result = await tuner.tune_threshold("intent_detection")
    
    # Assert
    assert result is None  # No debe tunear con pocos datos


@pytest.mark.asyncio
@pytest.mark.unit
async def test_threshold_tuner_ignores_small_changes(mock_clickhouse):
    """
    Test: Threshold tuner ignora cambios menores a 0.05.
    """
    # Mock: 150 muestras que sugieren threshold de 0.72 (actual: 0.70)
    mock_clickhouse.fetch = AsyncMock(return_value=[
        (0.72, True) for _ in range(150)
    ])
    
    tuner = ThresholdTuner()
    tuner.clickhouse = mock_clickhouse
    tuner.MIN_CHANGE = 0.05
    
    with patch.object(tuner, 'get_current_threshold', return_value=0.70):
        with patch.object(tuner, 'calculate_roc_metrics') as mock_roc:
            mock_roc.return_value = {
                "threshold": 0.72,  # Cambio de solo 0.02
                "precision": 0.85,
                "recall": 0.80,
                "f1_score": 0.82
            }
            
            # Act
            result = await tuner.tune_threshold("intent_detection")
            
            # Assert
            assert result is None  # No debe actualizar (cambio < 0.05)


@pytest.mark.asyncio
@pytest.mark.unit
async def test_threshold_tuner_applies_significant_changes(mock_clickhouse):
    """
    Test: Threshold tuner aplica cambios significativos (>0.05).
    """
    # Mock: Datos que sugieren threshold de 0.85 (actual: 0.70)
    mock_clickhouse.fetch = AsyncMock(return_value=[
        (0.85, True) for _ in range(150)
    ])
    
    tuner = ThresholdTuner()
    tuner.clickhouse = mock_clickhouse
    
    with patch.object(tuner, 'get_current_threshold', return_value=0.70):
        with patch.object(tuner, 'calculate_roc_metrics') as mock_roc:
            mock_roc.return_value = {
                "threshold": 0.85,  # Cambio de 0.15
                "precision": 0.90,
                "recall": 0.85,
                "f1_score": 0.87
            }
            
            with patch.object(tuner, 'save_threshold', new_callable=AsyncMock) as mock_save:
                # Act
                result = await tuner.tune_threshold("intent_detection")
                
                # Assert
                assert result is not None
                assert result["new_threshold"] == 0.85
                assert result["threshold_change"] == 0.15
                mock_save.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.integration
async def test_optimize_agent_full_workflow(mock_redis, mock_clickhouse):
    """
    Test de integración: Workflow completo de optimización.
    
    1. Analiza performance
    2. Detecta necesidad de optimización
    3. Genera variante
    4. Inicia A/B test
    """
    # Mock: Agente con bajo performance
    mock_clickhouse.fetch = AsyncMock(return_value=[
        (250, 175, 45.5, [['issue1']])  # 70% success rate
    ])
    
    optimizer = PromptOptimizer()
    optimizer.redis_client = mock_redis
    optimizer.clickhouse = mock_clickhouse
    
    # Mock agent
    with patch('app.pc.services.auto_improvement.prompt_optimizer.AgentRegistry.get') as mock_registry:
        mock_agent = MagicMock()
        mock_agent.system_prompt = "Old prompt"
        mock_registry.return_value = mock_agent
        
        # Mock GPT-4 response
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Improved prompt"
        
        with patch('app.pc.services.auto_improvement.prompt_optimizer.openai_client') as mock_openai:
            mock_openai.chat.completions.create = AsyncMock(return_value=mock_response)
            
            # Act
            test_id = await optimizer.optimize_agent("restaurant_agent")
            
            # Assert
            assert test_id is not None
            assert test_id.startswith("ab_test_")
            mock_redis.setex.assert_called_once()


# Ejecutar tests:
# pytest tests/test_auto_improvement.py -v
# pytest tests/test_auto_improvement.py -v -k "optimizer"
# pytest tests/test_auto_improvement.py -v -k "tuner"
