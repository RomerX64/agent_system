# ROADMAP COMPLETO - AGENT SYSTEM

**Last Updated**: February 1, 2026  
**Strategy**: Core-First Development → Messaging Channels Last  
**Total Duration**: 16-20 weeks (4-5 months)

---

## 📋 TABLE OF CONTENTS

1. [Estrategia General](#estrategia-general)
2. [Phase 1: Analytics & Auto-Improvement (3 weeks)](#phase-1-analytics--auto-improvement-3-weeks)
3. [Phase 2: Context Intelligence (2 weeks)](#phase-2-context-intelligence-2-weeks)
4. [Phase 3: Data Pipeline & ETL (3 weeks)](#phase-3-data-pipeline--etl-3-weeks)
5. [Phase 4: Orchestration & Multi-Agent (2 weeks)](#phase-4-orchestration--multi-agent-2-weeks)
6. [Phase 5: Observability & Monitoring (2 weeks)](#phase-5-observability--monitoring-2-weeks)
7. [Phase 6: Security & Compliance (2 weeks)](#phase-6-security--compliance-2-weeks)
8. [Phase 7: Testing & Quality Assurance (2 weeks)](#phase-7-testing--quality-assurance-2-weeks)
9. [Phase 8: Performance & Optimization (2 weeks)](#phase-8-performance--optimization-2-weeks)
10. [Phase 9: Messaging Channels Integration (4 weeks)](#phase-9-messaging-channels-integration-4-weeks)
11. [Milestones & Delivery](#milestones--delivery)
12. [Risk Management](#risk-management)

---

## ESTRATEGIA GENERAL

### Filosofía: Core-First, Channels-Last

```
┌─────────────────────────────────────────────────────────┐
│                  DESARROLLO POR CAPAS                    │
│                                                           │
│  Weeks 1-3: PHASE 1 - Analytics & Auto-Improvement ✅    │
│  └─ COMPLETADO: Feb 2026                                 │
│                                                           │
│  Week 4: PHASE 2 - Context Intelligence ✅                │
│  └─ COMPLETADO: 1 Feb 2026                               │
│     ├─ 4 estrategias de optimización implementadas       │
│     ├─ Multi-estilo summarization (4 estilos)            │
│     ├─ Cache híbrido Redis + PostgreSQL                  │
│     ├─ 10+ métricas Prometheus                           │
│     └─ Tests completos + demo script                     │
│                                                           │
│  Weeks 5-14: CORE SYSTEM                                 │
│  ├─ Data pipeline completo                               │
│  ├─ Multi-agent orchestration                            │
│  ├─ Observability completa                               │
│  ├─ Security hardening                                   │
│  ├─ Testing completo                                     │
│  └─ Performance optimization                             │
│                                                           │
│  Weeks 15-20: MESSAGING CHANNELS (LAST)                  │
│  ├─ WhatsApp Business API                                │
│  ├─ Telegram Bot                                         │
│  ├─ Instagram Messaging                                  │
│  ├─ Generic API Gateway                                  │
│  └─ Fallback mechanisms                                  │
└─────────────────────────────────────────────────────────┘
```

### Ventajas de Este Enfoque

✅ **Desarrollo independiente**: No depender de credenciales/APIs externas  
✅ **Testing robusto**: Probar core con data sintética  
✅ **Arquitectura sólida**: Garantizar que el motor funciona antes de agregar complejidad  
✅ **Flexibilidad**: Fácil agregar nuevos canales una vez core esté listo  
✅ **Debugging más fácil**: Aislar problemas del core vs problemas de integración  

### Testing Durante Core Development

Usaremos el **Generic Ingress API** (ya implementado) con:
- [scripts/simulate_webhook.py](../../scripts/simulate_webhook.py) - Simular mensajes
- Postman/Insomnia collections - Testing manual
- Pytest suite - Testing automatizado
- Data sintética - Conversaciones simuladas

---

## PHASE 1: Analytics & Auto-Improvement (3 weeks) ✅

**Objetivo**: Sistema de analytics completo y autónomo con mejora continua.

**Status**: ✅ **COMPLETADO** - Febrero 2026  
**Completitud**: 100% - Todos los componentes implementados y testeados

### Resumen de Implementación

✅ **Pipeline Analytics L1→L2→L3** completamente funcional  
✅ **ClickHouse** con 3 tablas + 2 vistas materializadas  
✅ **Motor de Auto-mejora** con A/B testing y threshold tuning  
✅ **API REST** con 4 endpoints operacionales  
✅ **5 Dashboards Grafana** pre-configurados  
✅ **20+ Tests automatizados** con pytest  
✅ **Scripts de setup y datos sintéticos** listos  
✅ **Documentación completa** en [PHASE1_IMPLEMENTATION_SUMMARY.md](../PHASE1_IMPLEMENTATION_SUMMARY.md)

**Ver detalles completos:** [doc/PHASE1_IMPLEMENTATION_SUMMARY.md](../PHASE1_IMPLEMENTATION_SUMMARY.md)

### Sprint 1.1: Analytics Auto-Trigger (Week 1)

**Duración**: 5 días laborables  
**Team**: 1 backend developer

#### Tasks

##### 1.1.1 Wire Analytics L1 to Events (2 days)
**File**: [app/pc/workers/analytics.py](../../app/pc/workers/analytics.py)

```python
# ADD: Event subscriber for L1
async def on_conversation_ended(ctx, event_data: dict):
    """
    Auto-triggered when conversation ends.
    Performs L1 rapid analysis (1-2s).
    """
    analytics_service = AnalyticsService()
    
    user_id = event_data["user_id"]
    duration = event_data["duration"]
    conversation_log = event_data["log"]
    
    # L1 Analysis
    logger.info(f"Starting L1 analysis for user {user_id}")
    result = await analytics_service.analyze_l1(user_id, duration, conversation_log)
    
    # Store in ClickHouse
    clickhouse = get_clickhouse_client()
    await clickhouse.execute(
        "INSERT INTO analytics_basic VALUES",
        [(
            user_id,
            result["sentiment"],
            result["success"],
            duration,
            datetime.utcnow()
        )]
    )
    
    # Trigger L2 if needed
    if result["success"] is False or result["sentiment"] == "negative":
        logger.warning(f"L2 analysis needed for user {user_id}")
        await ctx["redis"].enqueue_job(
            "analyze_l2",
            conversation_log=conversation_log,
            user_id=user_id,
            _queue_name="background_queue"
        )
    
    logger.info(f"L1 analysis complete for user {user_id}")

# Register subscriber
async def start_analytics_subscriber(redis_client):
    from core.events import EventManager
    event_manager = EventManager(redis_client)
    await event_manager.subscribe("conversation.ended", on_conversation_ended)
```

**Acceptance Criteria**:
- [ ] L1 triggers automatically on conversation end
- [ ] L2 triggers when success = false OR sentiment = negative
- [ ] Results stored in ClickHouse
- [ ] Logs with structlog
- [ ] Prometheus metric: `analytics_l1_completed_total`

---

##### 1.1.2 Emit conversation.ended Event (1 day)
**File**: [app/pc/workers/processing.py](../../app/pc/workers/processing.py)

```python
# ADD: After agent processing completes (line 36+)
from core.events import EventManager
import time

# Track conversation start
start_time = time.time()

# ... existing agent processing ...

# After response received
duration = time.time() - start_time

# Emit event
event_manager = EventManager(ctx["redis"])
await event_manager.emit("conversation.ended", {
    "user_id": sender,
    "duration": duration,
    "log": json.dumps({
        "messages": context.get("chat_history", []),
        "response": response,
        "agent": "restaurant_agent",
        "timestamp": datetime.utcnow().isoformat()
    }),
    "success": response is not None,
    "message_id": message_id
})

logger.info(f"Conversation ended event emitted for {sender}")
```

**Acceptance Criteria**:
- [ ] Event emitted after every conversation
- [ ] Includes duration, log, success flag
- [ ] Works with both successful and failed conversations
- [ ] Metric: `events_published_total{event_name="conversation.ended"}`

---

##### 1.1.3 L3 Daily Cron Job (1 day)
**File**: [app/pc/workers/main.py](../../app/pc/workers/main.py)

```python
from arq import cron

# ADD: L3 pattern detection worker
async def analyze_l3_daily(ctx):
    """
    Daily L3 analysis at 03:00 AM.
    Aggregates last 24h data and detects patterns.
    """
    logger.info("Starting L3 daily analysis")
    
    analytics_service = AnalyticsService()
    clickhouse = get_clickhouse_client()
    
    # Aggregate data from last 24h
    aggregated_data = await clickhouse.fetch("""
        SELECT
            COUNT(*) as total_conversations,
            AVG(duration) as avg_duration,
            SUM(CASE WHEN success = true THEN 1 ELSE 0 END) / COUNT(*) as success_rate,
            sentiment,
            COUNT(*) as sentiment_count
        FROM analytics_basic
        WHERE timestamp >= now() - INTERVAL 24 HOUR
        GROUP BY sentiment
    """)
    
    # Format for L3 analysis
    period = f"{(datetime.utcnow() - timedelta(days=1)).date()} to {datetime.utcnow().date()}"
    aggregated_json = json.dumps(aggregated_data)
    
    # Run L3 analysis
    patterns = await analytics_service.detect_patterns(period, aggregated_json)
    
    # Store in analytics_patterns table
    await clickhouse.execute(
        "INSERT INTO analytics_patterns VALUES",
        [(
            period,
            patterns["success_rate"],
            json.dumps(patterns["common_issues"]),
            json.dumps(patterns["trends"]),
            json.dumps(patterns.get("recommendations", [])),
            datetime.utcnow()
        )]
    )
    
    logger.info(f"L3 analysis complete. Success rate: {patterns['success_rate']}")
    
    return patterns

# ADD to WorkerSettings
class WorkerSettings:
    # ... existing settings ...
    
    cron_jobs = [
        cron(analyze_l3_daily, hour=3, minute=0, unique=True)
    ]
```

**Acceptance Criteria**:
- [ ] Runs daily at 03:00 AM automatically
- [ ] Aggregates last 24h data from ClickHouse
- [ ] Stores patterns in analytics_patterns table
- [ ] Sends summary to ops team (Slack/email)
- [ ] Metric: `analytics_l3_completed_total`

---

##### 1.1.4 ClickHouse Schema Setup (0.5 days)

**File**: Create `scripts/setup_clickhouse_analytics.py`

```python
from aiochclient import ChClient
import asyncio

async def create_analytics_tables():
    """
    Creates ClickHouse tables for analytics data.
    """
    client = ChClient(url="http://localhost:8123", database="analytics")
    
    # analytics_basic (L1)
    await client.execute("""
        CREATE TABLE IF NOT EXISTS analytics_basic (
            user_id String,
            sentiment String,
            success Bool,
            duration Float64,
            timestamp DateTime
        ) ENGINE = MergeTree()
        ORDER BY timestamp
    """)
    
    # analytics_deep (L2)
    await client.execute("""
        CREATE TABLE IF NOT EXISTS analytics_deep (
            conversation_id String,
            user_id String,
            quality_score Float64,
            issues Array(String),
            recommendations Array(String),
            timestamp DateTime
        ) ENGINE = MergeTree()
        ORDER BY timestamp
    """)
    
    # analytics_patterns (L3)
    await client.execute("""
        CREATE TABLE IF NOT EXISTS analytics_patterns (
            period String,
            success_rate Float64,
            common_issues String,  -- JSON
            trends String,  -- JSON
            recommendations String,  -- JSON
            timestamp DateTime
        ) ENGINE = MergeTree()
        ORDER BY timestamp
    """)
    
    print("✅ Analytics tables created successfully")

if __name__ == "__main__":
    asyncio.run(create_analytics_tables())
```

**Run**: `python scripts/setup_clickhouse_analytics.py`

---

##### 1.1.5 Integration Testing (1 day)

**File**: Create `tests/test_analytics_flow.py`

```python
import pytest
from app.pc.services.analytics_service import AnalyticsService
from core.events import EventManager

@pytest.mark.asyncio
async def test_analytics_l1_auto_trigger(redis_client, clickhouse_client):
    """
    Test that L1 analysis triggers automatically on conversation.ended event.
    """
    # Setup
    event_manager = EventManager(redis_client)
    
    # Emit conversation.ended event
    await event_manager.emit("conversation.ended", {
        "user_id": "test_user",
        "duration": 15.5,
        "log": json.dumps({"messages": ["Hello", "Goodbye"]}),
        "success": True
    })
    
    # Wait for async processing
    await asyncio.sleep(3)
    
    # Verify L1 result in ClickHouse
    result = await clickhouse_client.fetchrow(
        "SELECT * FROM analytics_basic WHERE user_id = 'test_user' ORDER BY timestamp DESC LIMIT 1"
    )
    
    assert result is not None
    assert result["sentiment"] in ["positive", "neutral", "negative"]
    assert result["success"] is True
    assert result["duration"] == 15.5

@pytest.mark.asyncio
async def test_l2_trigger_on_failure():
    """Test that L2 triggers when L1 detects failure"""
    # TODO: Implement

@pytest.mark.asyncio
async def test_l3_daily_aggregation():
    """Test L3 pattern detection with 24h data"""
    # TODO: Implement
```

---

### Sprint 1.2: Auto-Improvement Engine (Week 2)

**Duración**: 5 días  
**Team**: 1 backend developer + 1 ML engineer

#### Tasks

##### 1.2.1 Prompt Optimization System (3 days)

**File**: Create `app/pc/services/auto_improvement/prompt_optimizer.py`

```python
from typing import List, Dict
import json
from datetime import datetime, timedelta

class PromptOptimizer:
    """
    Analyzes conversation success rates and suggests prompt improvements.
    """
    
    async def analyze_prompt_effectiveness(self, agent_name: str, lookback_days: int = 7):
        """
        Analyzes effectiveness of current prompts.
        Returns suggestions for improvements.
        """
        clickhouse = get_clickhouse_client()
        
        # Get recent conversations
        data = await clickhouse.fetch(f"""
            SELECT
                sentiment,
                success,
                COUNT(*) as count
            FROM analytics_basic
            WHERE timestamp >= now() - INTERVAL {lookback_days} DAY
            GROUP BY sentiment, success
        """)
        
        success_rate = self._calculate_success_rate(data)
        
        if success_rate < 0.80:  # Below 80%
            suggestions = await self._generate_prompt_suggestions(data, agent_name)
            return {
                "needs_optimization": True,
                "current_success_rate": success_rate,
                "suggestions": suggestions
            }
        
        return {
            "needs_optimization": False,
            "current_success_rate": success_rate
        }
    
    async def _generate_prompt_suggestions(self, data: List[Dict], agent_name: str):
        """
        Uses GPT-4 to suggest prompt improvements based on analytics.
        """
        prompt = f"""
        Analyze the following conversation analytics and suggest improvements to the agent's system prompt.
        
        Current Success Rate: {self._calculate_success_rate(data):.2%}
        
        Sentiment Distribution:
        {json.dumps(data, indent=2)}
        
        Current System Prompt:
        [Load from agent configuration]
        
        Suggest 3 specific improvements to increase success rate and positive sentiment.
        """
        
        # Use GPT-4 for analysis
        llm_response = await self._call_llm(prompt)
        
        return llm_response
    
    async def apply_prompt_optimization(self, agent_name: str, new_prompt: str):
        """
        A/B tests new prompt vs current prompt.
        """
        # Store new prompt variant
        await redis.setex(
            f"prompt_variant:{agent_name}:v2",
            86400,  # 24h
            new_prompt
        )
        
        # Track which users see which variant (50/50 split)
        # Implement A/B testing logic
        ...
```

**Acceptance Criteria**:
- [ ] Analyzes prompt effectiveness weekly
- [ ] Generates suggestions when success < 80%
- [ ] A/B tests new prompts
- [ ] Tracks improvement metrics

---

##### 1.2.2 Threshold Auto-Tuning (2 days)

**File**: Create `app/pc/services/auto_improvement/threshold_tuner.py`

```python
class ThresholdTuner:
    """
    Automatically tunes detection thresholds based on historical data.
    """
    
    async def tune_confidence_threshold(self):
        """
        Analyzes false positives/negatives and adjusts confidence thresholds.
        """
        # Example: Tune intent detection confidence
        # Current threshold: 0.7
        # Analyze last 1000 conversations
        # Find optimal threshold that maximizes accuracy
        
        clickhouse = get_clickhouse_client()
        
        data = await clickhouse.fetch("""
            SELECT
                intention_confidence,
                success
            FROM conversations
            WHERE timestamp >= now() - INTERVAL 7 DAY
            LIMIT 1000
        """)
        
        # Calculate optimal threshold using ROC curve
        optimal_threshold = self._calculate_optimal_threshold(data)
        
        if abs(optimal_threshold - 0.7) > 0.05:  # Significant change
            logger.info(f"Updating confidence threshold: 0.7 → {optimal_threshold}")
            await self._update_threshold(optimal_threshold)
        
        return optimal_threshold
```

---

### Sprint 1.3: Analytics Dashboard (Week 3)

**Duración**: 5 días  
**Team**: 1 frontend developer + 1 backend developer

#### Tasks

##### 1.3.1 Grafana Dashboards (3 days)

Create 5 Grafana dashboards:

1. **Operations Dashboard**
   - Message volume (per hour)
   - Worker queue depth
   - Average response time
   - Error rate

2. **Business Dashboard**
   - Conversion rate (successful conversations)
   - User engagement metrics
   - Top intents detected
   - Sentiment distribution

3. **Performance Dashboard**
   - LLM latency (p50, p95, p99)
   - Database query times
   - Cache hit rates
   - Worker processing time

4. **Analytics Dashboard**
   - L1/L2/L3 completion times
   - Success rate trends (7/30 days)
   - Common failure reasons
   - Prompt effectiveness scores

5. **Per-Agent Dashboard**
   - Agent-specific metrics
   - Tool usage frequency
   - Conversation flow visualization

**Files**: `grafana/dashboards/*.json`

---

##### 1.3.2 Real-Time Analytics API (2 days)

**File**: Create `app/pc/api/v1/analytics/router.py`

```python
from fastapi import APIRouter, Query
from datetime import datetime, timedelta

router = APIRouter(prefix="/analytics", tags=["Analytics"])

@router.get("/summary")
async def get_analytics_summary(
    period: str = Query("24h", regex="^(1h|24h|7d|30d)$")
):
    """
    Returns real-time analytics summary.
    """
    clickhouse = get_clickhouse_client()
    
    # Map period to hours
    hours = {"1h": 1, "24h": 24, "7d": 168, "30d": 720}[period]
    
    data = await clickhouse.fetch(f"""
        SELECT
            COUNT(*) as total_conversations,
            AVG(duration) as avg_duration,
            SUM(CASE WHEN success THEN 1 ELSE 0 END) / COUNT(*) as success_rate,
            sentiment,
            COUNT(*) as sentiment_count
        FROM analytics_basic
        WHERE timestamp >= now() - INTERVAL {hours} HOUR
        GROUP BY sentiment
    """)
    
    return {
        "period": period,
        "data": data,
        "generated_at": datetime.utcnow()
    }

@router.get("/trends")
async def get_trends(days: int = 7):
    """
    Returns success rate trends over time.
    """
    # Time-series data for charting
    ...

@router.get("/agent/{agent_name}/metrics")
async def get_agent_metrics(agent_name: str):
    """
    Returns per-agent metrics.
    """
    ...
```

---
 ✅

**Status:** ✅ COMPLETADO (1 Feb 2026)

#### Tasks

##### 2.1.1 Progressive Summary Strategy (2 days) ✅

**Status:** ✅ IMPLEMENTADO

**File**: [app/pc/services/context/strategies.py](../../app/pc/services/context/strategies.py) (Lines 48-105)

**Implementación:**
```python
class ProgressiveSummaryStrategy(ContextStrategy):
    """
    For 4-8K token conversations.
    Keeps last 10 messages verbatim, summarizes older ones.
    Compression: 50%
    """
    
    async def apply_async(self, messages: List[Dict[str, str]], 
                         token_limit: int, style: str = "conversational"):
        # Keep last 10 messages
        recent_messages = messages[-10:]
        older_messages = messages[:-10]
        
        if not older_messages:
            return messages, "PROGRESSIVE_SUMMARY"
        
        # Summarize with worker
        from app.pc.workers.summarizer import summarize_context
        summary_text = await summarize_context(
            ctx={}, 
            conversation_id="context_optimization",
            text_to_summarize=messages_text,
            style=style,
            max_tokens=500  # 50% compression
        )
        
        context_message = {
            "role": "system",
            "content": f"Previous conversation context:\n{summary_text}",
            "metadata": {
                "type": "progressive_summary",
                "original_message_count": len(older_messages),
                "compression_ratio": 0.5,
                "style": style
            }
        }
        
        return [context_message] + recent_messages, "PROGRESSIVE_SUMMARY"
```

**Testing:** ✅ 14 tests en `tests/test_phase2_context_strategies.py`

---

##### 2.1.2 Aggressive Summary Strategy (2 days) ✅

**Status:** ✅ IMPLEMENTADO

**File**: [app/pc/services/context/strategies.py](../../app/pc/services/context/strategies.py) (Lines 108-165)

**Implementación:**
```python
class AggressiveSummaryStrategy(ContextStrategy):
    """
    For 8-16K token conversations.
    Keeps last 5 messages, aggressively summarizes rest (70% compression).
    """
    
    async def apply_async(self, messages: List[Dict[str, str]], 
                         token_limit: int, style: str = "executive"):
        recent_messages = messages[-5:]
        older_messages = messages[:-5]
        
        if not older_messages:
            return messages, "AGGRESSIVE_SUMMARY"
        
        # Aggressive summarization
        summary_text = await summarize_context(
            ctx={},
            conversation_id="context_optimization",
            text_to_summarize=messages_text,
            style=style,
            max_tokens=300  # 70% compression
        )
        
        context_message = {
            "role": "system",
            "content": f"Executive summary of conversation:\n{summary_text}",
            "metadata": {
                "type": "aggressive_summary",
                "original_message_count": len(older_messages),
                "compression_ratio": 0.7,
                "style": style
            }
        }
        
        return [context_message] + recent_messages, "AGGRESSIVE_SUMMARY"
```

**Testing:** ✅ Incluido en tests unitarios

---

##### 2.1.3 Context Optimizer Completion (1 day) ✅

**Status:** ✅ IMPLEMENTADO
**Status Actual**: ✅ 100% COMPLETO - Todas las estrategias implementadas (1 Feb 2026)

### Sprint 2.1: Advanced Context Strategies (Week 4)

#### Tasks

##### 2.1.1 Progressive Summary Strategy (2 days)

**File**: [app/pc/services/context/strategies.py](../../app/pc/services/context/strategies.py)

```python
# UNCOMMENT and complete (lines 50-80)
class ProgressiveSummaryStrategy(ContextStrategy):
    """
    For 4-8K token conversations.
    Keeps last 10 messages verbatim, summarizes older ones.
    """
    
    def __init__(self):
        self.summarizer = SummarizerService()
    
    async def optimize(self, messages: List[dict], token_count: int) -> List[dict]:
        if token_count < 4000 or token_count > 8000:
            return messages  # Not applicable
        
        # Keep last 10 messages
        recent_messages = messages[-10:]
        older_messages = messages[:-10]
        
        if not older_messages:
            return messages
        
        # Summarize older messages
        logger.info(f"Progressive summary: {len(older_messages)} messages to summarize")
        summary_text = await self.summarizer.summarize(
            older_messages,
            max_tokens=500,  # Compressed to 500 tokens
            style="conversational"
        )
        
        # Create context message
        context_message = {
            "role": "system",
            "content": f"Previous conversation context:\n{summary_text}",
            "metadata": {
                "type": "progressive_summary",
                "original_message_count": len(older_messages),
                "compression_ratio": 0.5
            }
        }
        
        return [context_message] + recent_messages
```

**Testing**:
```python
# Test with 6K token conversation
conversation = generate_test_conversation(token_count=6000)
strategy = ProgressiveSummaryStrategy()
optimized = await strategy.optimize(conversation, 6000)
assert len(optimized) <= 11  # 1 summary + 10 recent
```

---

##### 2.1.2 Aggressive Summary Strategy (2 days)

```python
class AggressiveSummaryStrategy(ContextStrategy):
    """
    For 8-16K token conversations.
    Keeps last 5 messages, aggressively summarizes rest (70% compression).
    """
    
    async def optimize(self, messages: List[dict], token_count: int) -> List[dict]:
        if token_count < 8000 or token_count > 16000:
            return messages
        
        recent_messages = messages[-5:]
        older_messages = messages[:-5]
        
        if not older_messages:
            return messages
        
        # Aggressive summarization
        logger.info(f"Aggressive summary: {len(older_messages)} messages (70% compression)")
        summary_text = await self.summarizer.summarize(
            older_messages,
            max_tokens=300,  # Aggressive compression
            style="executive",  # Key points only
            compression_ratio=0.7
        )
        
        context_message = {
            "role": "system",
            "content": f"Executive summary:\n{summary_text}",
            "metadata": {
                "type": "aggressive_summary",
                "original_message_count": len(older_messages),
                "compression_ratio": 0.7
            }
        }
        
        return [context_message] + recent_messages
```

---

##### 2.1.3 Context Optimizer Completion (1 day)

**File**: [app/pc/services/context/context_optimizer.py](../../app/pc/services/context/context_optimizer.py)

```python
# Update to use all 4 strategies
class ContextOptimizer:
    def __init__(self):
        self.strategies = {
            "full": FullContextStrategy(),
            "progressive": ProgressiveSummaryStrategy(),
            "aggressive": AggressiveSummaryStrategy(),
            "sliding": SlidingWindowStrategy()
        }
        self.token_counter = TokenCounter()
    
    async def optimize(self, messages: List[dict]) -> List[dict]:
        """
        Automatically selects and applies best strategy.
        """
        token_count = await self.token_counter.count(messages)
        
        # Select strategy based on token count
        if token_count < 4000:
            strategy = self.strategies["full"]
        elif 4000 <= token_count < 8000:
            strategy = self.strategies["progressive"]
        elif 8000 <= token_count < 16000:
            strategy = self.strategies["aggressive"]
        else:  # > 16K
            strategy = self.strategies["sliding"]
        
        logger.info(f"Using {strategy.__class__.__name__} for {token_count} tokens")
        
        optimized = await strategy.optimize(messages, token_count)
        
        # Track metrics
        self._track_optimization_metrics(
            original_tokens=token_count,
            optimized_tokens=await self.token_counter.count(optimized),
            strategy=strategy.__class__.__name__
        )
        
        return optimized
```

---

### Sprint 2.2: Enhanced Summarizer (Week 5)

#### Tasks

##### 2.2.1 Multi-Style Summarization (2 days)

**File**: [app/pc/workers/summarizer.py](../../app/pc/workers/summarizer.py)

```python
class SummarizerService:
    """Enhanced summarizer with multiple styles."""
    
    async def summarize(
        self,
        messages: List[dict],
        max_tokens: int = 500,
        style: str = "conversational",
        compression_ratio: float = 0.5
    ) -> str:
        """
        Summarizes messages with specified style.
        
        Styles:
        - conversational: Natural flow, keeps personality
        - executive: Key points only, bullet format
        - factual: Just facts, no opinions
        - technical: Include technical details
        """
        prompts = {
            "conversational": """
                Summarize the following conversation naturally, maintaining the conversational flow.
                Focus on: key topics discussed, decisions made, action items.
                Keep the personality and tone of the conversation.
            """,
            "executive": """
                Provide an executive summary in bullet points:
                - Main topics discussed
                - Decisions made
                - Action items
                - Outstanding questions
                Maximum 5 bullets.
            """,
            "factual": """
                Summarize only the factual information exchanged:
                - Data shared
                - Answers provided
                - Confirmations made
                Exclude opinions and small talk.
            """,
            "technical": """
                Technical summary including:
                - Specific numbers, dates, times
                - Technical terms used
                - Configuration or settings discussed
                - Error messages or issues mentioned
            """
        }
        
        # Format messages
        conversation_text = self._format_messages(messages)
        
        # Build prompt
        prompt = f"""
        {prompts[style]}
        
        Original conversation ({len(messages)} messages):
        {conversation_text}
        
        Target length: ~{max_tokens} tokens (compression: {compression_ratio:.0%})
        
        Summary:
        """
        
        # Call LLM with fallback
        summary = await self._call_llm_with_fallback(prompt)
        
        return summary
```

---

##### 2.2.2 Summarization Quality Metrics (1 day)

Track summarization effectiveness:

```python
# Metrics to track:
- compression_ratio_achieved (vs target)
- summary_latency_seconds
- summarization_cost (tokens used)
- coherence_score (LLM self-evaluation)
```

---

##### 2.2.3 Context Cache Layer (2 days)

**File**: Create `app/pc/services/context/context_cache.py`

```python
class ContextCache:
    """
    Caches optimized contexts to avoid re-processing.
    """
    
    def __init__(self, redis_client):
        self.redis = redis_client
        self.ttl = 3600  # 1 hour
    
    async def get(self, conversation_id: str, message_count: int) -> Optional[List[dict]]:
        """
        Retrieves cached context if available.
        Key: conversation_id + message_count (cache invalidates on new messages)
        """
        cache_key = f"context:{conversation_id}:{message_count}"
        cached = await self.redis.get(cache_key)
        
        if cached:
            logger.info(f"Context cache HIT for {conversation_id}")
            return json.loads(cached)
        
        logger.info(f"Context cache MISS for {conversation_id}")
        return None
    
    async def set(self, conversation_id: str, message_count: int, context: List[dict]):
        """Caches optimized context."""
        cache_key = f"context:{conversation_id}:{message_count}"
        await self.redis.setex(
            cache_key,
            self.ttl,
            json.dumps(context)
        )
```

**Benefits**:
- Avoid re-summarizing same conversation
- Reduce LLM costs (summarization costs)
- Faster response times

---

## PHASE 3: Data Pipeline & ETL (3 weeks)

**Objetivo**: Pipeline completo de datos con migrations automáticas.

**Status Actual**: 10% - Placeholder only

### Sprint 3.1: ETL Core Implementation (Week 6)

#### Tasks

##### 3.1.1 Daily Batch Job (3 days)

**File**: [core/engine/db_placeholder.py](../../core/engine/db_placeholder.py) → Rename to `etl_pipeline.py`

```python
from datetime import datetime, timedelta
from sqlalchemy import select, update, delete
from aiochclient import ChClient
import gzip
import json

class ETLPipeline:
    """
    Migrates hot data (Postgres) to cold storage (ClickHouse).
    """
    
    def __init__(self):
        self.postgres = get_async_session()
        self.clickhouse = ChClient(url="http://clickhouse:8123", database="analytics")
        self.cutoff_days = 30
        self.batch_size = 10000
    
    async def run_daily_migration(self):
        """
        Main ETL job - runs daily at 03:00 AM.
        """
        logger.info("Starting ETL daily migration")
        
        cutoff_date = datetime.utcnow() - timedelta(days=self.cutoff_days)
        
        # Migrate tables
        await self._migrate_messages(cutoff_date)
        await self._migrate_conversations(cutoff_date)
        await self._migrate_events(cutoff_date)
        
        # Verify
        await self._verify_migration(cutoff_date)
        
        # Cleanup Postgres
        await self._cleanup_postgres(cutoff_date)
        
        # Archive to S3 (optional)
        # await self._archive_to_s3(cutoff_date)
        
        logger.info("ETL daily migration completed")
    
    async def _migrate_messages(self, cutoff_date: datetime):
        """Migrate messages table."""
        logger.info(f"Migrating messages older than {cutoff_date}")
        
        async with self.postgres as session:
            # Query in batches
            offset = 0
            while True:
                result = await session.execute(
                    select(Message)
                    .where(Message.created_at < cutoff_date)
                    .where(Message.archived == False)
                    .limit(self.batch_size)
                    .offset(offset)
                )
                
                messages = result.scalars().all()
                
                if not messages:
                    break
                
                # Transform to columnar format
                data = self._transform_messages(messages)
                
                # Insert to ClickHouse
                await self.clickhouse.execute(
                    "INSERT INTO messages_log VALUES",
                    data
                )
                
                logger.info(f"Migrated {len(messages)} messages (offset: {offset})")
                offset += self.batch_size
                
                # Avoid overwhelming DB
                await asyncio.sleep(0.1)
    
    def _transform_messages(self, messages: List[Message]) -> List[tuple]:
        """Transform Postgres rows to ClickHouse format."""
        return [
            (
                msg.id,
                msg.user_id,
                msg.conversation_id,
                msg.content,
                msg.role,
                msg.created_at,
                msg.metadata or {}
            )
            for msg in messages
        ]
    
    async def _verify_migration(self, cutoff_date: datetime):
        """Verify row counts match."""
        # Count in Postgres
        async with self.postgres as session:
            pg_count = await session.scalar(
                select(func.count(Message.id))
                .where(Message.created_at < cutoff_date)
                .where(Message.archived == False)
            )
        
        # Count in ClickHouse
        ch_count = await self.clickhouse.fetchval(
            "SELECT COUNT(*) FROM messages_log WHERE created_at < %(cutoff)s",
            {"cutoff": cutoff_date}
        )
        
        if pg_count != ch_count:
            error_msg = f"ETL verification FAILED: Postgres={pg_count}, ClickHouse={ch_count}"
            logger.error(error_msg)
            raise Exception(error_msg)
        
        logger.info(f"ETL verification PASSED: {pg_count} rows migrated")
    
    async def _cleanup_postgres(self, cutoff_date: datetime):
        """Soft delete migrated records."""
        async with self.postgres as session:
            # Mark as archived
            await session.execute(
                update(Message)
                .where(Message.created_at < cutoff_date)
                .values(archived=True, archived_at=datetime.utcnow())
            )
            
            await session.commit()
            
            # Vacuum (optional, can be heavy)
            # await session.execute("VACUUM ANALYZE messages")
        
        logger.info("Postgres cleanup completed")
```

**ClickHouse Schema**:

```sql
-- messages_log (cold storage)
CREATE TABLE IF NOT EXISTS messages_log (
    id String,
    user_id String,
    conversation_id String,
    content String,
    role String,
    created_at DateTime,
    metadata String  -- JSON
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(created_at)
ORDER BY (user_id, created_at);

-- conversations_log
CREATE TABLE IF NOT EXISTS conversations_log (
    id String,
    user_id String,
    channel String,
    started_at DateTime,
    ended_at DateTime,
    message_count UInt32,
    success Bool,
    metadata String
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(started_at)
ORDER BY (user_id, started_at);

-- events_log
CREATE TABLE IF NOT EXISTS events_log (
    event_name String,
    user_id String,
    data String,  -- JSON
    timestamp DateTime
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(timestamp)
ORDER BY (event_name, timestamp);
```

---

##### 3.1.2 Real-Time Stream Processing (2 days)

**File**: Create `app/pc/workers/stream_processor.py`

```python
class StreamProcessor:
    """
    Real-time data streaming: Redis events → ClickHouse.
    Processes events in 10-second windows.
    """
    
    def __init__(self):
        self.clickhouse = get_clickhouse_client()
        self.buffer = []
        self.buffer_max_size = 1000
        self.flush_interval = 10  # seconds
    
    async def start_streaming(self):
        """
        Subscribes to Redis events and streams to ClickHouse.
        """
        pubsub = redis.pubsub()
        await pubsub.subscribe("events:*")
        
        asyncio.create_task(self._flush_periodically())
        
        async for message in pubsub.listen():
            if message["type"] == "message":
                await self._process_event(message)
    
    async def _process_event(self, message):
        """Adds event to buffer."""
        event_data = json.loads(message["data"])
        
        self.buffer.append((
            message["channel"].replace("events:", ""),
            event_data.get("user_id", ""),
            json.dumps(event_data),
            datetime.utcnow()
        ))
        
        # Flush if buffer full
        if len(self.buffer) >= self.buffer_max_size:
            await self._flush_buffer()
    
    async def _flush_buffer(self):
        """Writes buffered events to ClickHouse."""
        if not self.buffer:
            return
        
        try:
            await self.clickhouse.execute(
                "INSERT INTO events_log VALUES",
                self.buffer
            )
            
            logger.info(f"Flushed {len(self.buffer)} events to ClickHouse")
            self.buffer = []
            
        except Exception as e:
            logger.error(f"Failed to flush events: {e}")
    
    async def _flush_periodically(self):
        """Flushes buffer every 10 seconds."""
        while True:
            await asyncio.sleep(self.flush_interval)
            await self._flush_buffer()
```

**Run as background worker**:
```python
# Add to workers/main.py
asyncio.create_task(StreamProcessor().start_streaming())
```

---

### Sprint 3.2: Data Retention & Archival (Week 7)

#### Tasks

##### 3.2.1 S3 Archival for Long-Term Storage (2 days)

**File**: Create `app/pc/services/archival/s3_archiver.py`

```python
import boto3
import gzip

class S3Archiver:
    """
    Archives ClickHouse data to S3 for 7-year retention.
    """
    
    def __init__(self):
        self.s3 = boto3.client('s3')
        self.bucket = os.getenv("S3_ARCHIVE_BUCKET")
    
    async def archive_monthly_data(self, year: int, month: int):
        """
        Archives one month of data to S3.
        Called on 1st day of each month for previous month.
        """
        logger.info(f"Archiving data for {year}-{month:02d}")
        
        clickhouse = get_clickhouse_client()
        
        # Export data
        data = await clickhouse.fetch(f"""
            SELECT *
            FROM messages_log
            WHERE toYYYYMM(created_at) = {year}{month:02d}
        """)
        
        # Compress
        json_data = json.dumps([dict(row) for row in data])
        compressed = gzip.compress(json_data.encode())
        
        # Upload to S3
        s3_key = f"archives/messages/{year}/{month:02d}/messages.json.gz"
        
        self.s3.put_object(
            Bucket=self.bucket,
            Key=s3_key,
            Body=compressed,
            StorageClass='GLACIER_IR',  # Instant Retrieval, cheaper
            Metadata={
                'year': str(year),
                'month': str(month),
                'record_count': str(len(data)),
                'archived_at': datetime.utcnow().isoformat()
            }
        )
        
        logger.info(f"Archived {len(data)} records to s3://{self.bucket}/{s3_key}")
        
        return s3_key
```

**Cron Job** (1st day of month):
```python
cron_jobs = [
    cron(
        archive_previous_month,
        day=1,
        hour=4,
        minute=0
    )
]
```

---

##### 3.2.2 Data Retention Policies (1 day)

**File**: Create `app/pc/services/retention/retention_manager.py`

```python
class RetentionManager:
    """
    Enforces data retention policies across all databases.
    """
    
    RETENTION_POLICIES = {
        "postgres": {
            "messages": 30,  # days
            "conversations": 30,
            "events": 7
        },
        "clickhouse": {
            "messages_log": 365,  # days
            "analytics_basic": 90,
            "events_log": 30
        },
        "redis": {
            "cache": 1,  # days
            "sessions": 1,
            "rate_limits": 1
        },
        "s3_glacier": {
            "archives": 2555  # 7 years
        }
    }
    
    async def enforce_retention_policies(self):
        """
        Runs daily to enforce retention across all databases.
        """
        logger.info("Enforcing retention policies")
        
        # Postgres cleanup
        await self._cleanup_postgres()
        
        # ClickHouse cleanup
        await self._cleanup_clickhouse()
        
        # Redis cleanup (TTL handles this automatically)
        
        logger.info("Retention policies enforced")
    
    async def _cleanup_clickhouse(self):
        """Deletes old data from ClickHouse."""
        clickhouse = get_clickhouse_client()
        
        for table, days in self.RETENTION_POLICIES["clickhouse"].items():
            cutoff = datetime.utcnow() - timedelta(days=days)
            
            await clickhouse.execute(f"""
                ALTER TABLE {table}
                DELETE WHERE timestamp < %(cutoff)s
            """, {"cutoff": cutoff})
            
            logger.info(f"Cleaned {table}: removed data older than {days} days")
```

---

### Sprint 3.3: Data Quality & Monitoring (Week 8)

#### Tasks

##### 3.3.1 Data Quality Checks (2 days)

**File**: Create `scripts/data_quality_checks.py`

```python
class DataQualityChecker:
    """
    Validates data quality across pipeline.
    """
    
    async def run_quality_checks(self):
        """
        Runs suite of quality checks.
        """
        checks = [
            self._check_row_counts(),
            self._check_null_values(),
            self._check_duplicates(),
            self._check_data_freshness(),
            self._check_schema_consistency()
        ]
        
        results = await asyncio.gather(*checks, return_exceptions=True)
        
        # Report results
        for check_name, result in results:
            if isinstance(result, Exception):
                logger.error(f"Quality check FAILED: {check_name} - {result}")
            else:
                logger.info(f"Quality check PASSED: {check_name}")
    
    async def _check_row_counts(self):
        """Verifies row counts match across databases."""
        # Compare Postgres + ClickHouse counts
        ...
    
    async def _check_null_values(self):
        """Checks for unexpected NULL values."""
        ...
    
    async def _check_data_freshness(self):
        """Ensures data is being ingested (no stale data)."""
        clickhouse = get_clickhouse_client()
        
        latest_message = await clickhouse.fetchval(
            "SELECT MAX(created_at) FROM messages_log"
        )
        
        age_minutes = (datetime.utcnow() - latest_message).total_seconds() / 60
        
        if age_minutes > 60:  # No messages in last hour
            raise Exception(f"Data is stale! Latest message: {age_minutes:.0f} min ago")
```

**Run daily**:
```python
cron_jobs = [
    cron(DataQualityChecker().run_quality_checks, hour=6, minute=0)
]
```

---

##### 3.3.2 ETL Monitoring Dashboard (2 days)

Create Grafana dashboard for ETL:

**Metrics**:
- ETL job duration
- Records migrated per run
- Verification pass/fail
- Data lag (Postgres vs ClickHouse)
- Storage usage (Postgres, ClickHouse, S3)

---

##### 3.3.3 Data Recovery Procedures (1 day)

**File**: Create `scripts/data_recovery.py`

```python
async def recover_from_s3(year: int, month: int, table: str):
    """
    Recovers archived data from S3 back to ClickHouse.
    """
    s3 = boto3.client('s3')
    bucket = os.getenv("S3_ARCHIVE_BUCKET")
    
    # Download from S3
    s3_key = f"archives/{table}/{year}/{month:02d}/{table}.json.gz"
    obj = s3.get_object(Bucket=bucket, Key=s3_key)
    
    # Decompress
    compressed_data = obj['Body'].read()
    json_data = gzip.decompress(compressed_data).decode()
    data = json.loads(json_data)
    
    # Insert to ClickHouse
    clickhouse = get_clickhouse_client()
    await clickhouse.execute(
        f"INSERT INTO {table} VALUES",
        [tuple(row.values()) for row in data]
    )
    
    logger.info(f"Recovered {len(data)} records from S3 to {table}")
```

---

## PHASE 4: Orchestration & Multi-Agent (2 weeks)

**Objetivo**: Sistema multi-agente robusto con orquestación inteligente.

**Status Actual**: 90% - Base working, needs expansion

### Sprint 4.1: Advanced Agent System (Week 9)

#### Tasks

##### 4.1.1 Specialized Agent Types (3 days)

Separate monolithic RestaurantAgent into specialized agents:

**File**: Create `app/client/graph/specialized/`

1. **DetectorAgent** - Intent detection
```python
class DetectorAgent(BaseAgent):
    """
    Detects user intention from input.
    Returns: {intent, confidence, entities}
    """
    
    async def process_message(self, message: str, context: dict):
        # Use lightweight model (GPT-3.5-turbo) for speed
        # Extract intent: reservation, query, cancellation, etc.
        ...
```

2. **OrchestratorAgent** - Workflow coordination
```python
class OrchestratorAgent(BaseAgent):
    """
    Coordinates multi-step workflows.
    Maintains conversation state across turns.
    """
    
    async def process_message(self, message: str, context: dict):
        # Manage conversation flow
        # Determine next step in workflow
        ...
```

3. **ExtractorAgent** - Entity extraction
```python
class ExtractorAgent(BaseAgent):
    """
    Extracts structured data from natural language.
    Returns: {date, time, guests, name, etc.}
    """
    
    async def process_message(self, message: str, context: dict):
        # Extract entities using NER
        # Validate and normalize data
        ...
```

4. **GeneratorAgent** - Response generation
```python
class GeneratorAgent(BaseAgent):
    """
    Generates natural language responses.
    """
    
    async def process_message(self, message: str, context: dict):
        # Generate human-like response
        # Apply brand voice
        ...
```

**Integration**:
```python
# Supervisor routes through specialized agents
User message
  → DetectorAgent (identify intent)
  → ExtractorAgent (extract data)
  → OrchestratorAgent (coordinate workflow)
  → [Business Tools]
  → GeneratorAgent (format response)
  → User
```

---

##### 4.1.2 Multi-Agent Collaboration (2 days)

**File**: Update [core/engine/supervisor.py](../../core/engine/supervisor.py)

```python
class AdvancedSupervisor:
    """
    Enhanced supervisor with parallel agent execution.
    """
    
    async def orchestrate(self, user_message: str, context: dict):
        """
        Orchestrates multi-agent workflow.
        """
        # Step 1: Parallel intent detection & entity extraction
        intent_task = self.detector.process_message(user_message, context)
        entities_task = self.extractor.process_message(user_message, context)
        
        intent, entities = await asyncio.gather(intent_task, entities_task)
        
        # Step 2: Route to specialized agent
        if intent["type"] == "reservation":
            result = await self.reservation_agent.process(entities, context)
        elif intent["type"] == "query":
            result = await self.query_agent.process(entities, context)
        else:
            result = await self.general_agent.process(user_message, context)
        
        # Step 3: Generate response
        response = await self.generator.format_response(result, context)
        
        return response
```

---

### Sprint 4.2: Agent Registry & Discovery (Week 10)

#### Tasks

##### 4.2.1 Dynamic Agent Loading (2 days)

**File**: Update [core/agents/registry.py](../../core/agents/registry.py)

```python
class EnhancedAgentRegistry:
    """
    Advanced registry with dynamic loading and versioning.
    """
    
    _agents: Dict[str, Dict[str, IAgent]] = {}  # {name: {version: agent}}
    
    @classmethod
    def register(cls, agent: IAgent, version: str = "v1"):
        """
        Registers agent with version support.
        """
        if agent.name not in cls._agents:
            cls._agents[agent.name] = {}
        
        cls._agents[agent.name][version] = agent
        logger.info(f"Registered {agent.name} {version}")
    
    @classmethod
    def get(cls, name: str, version: str = "latest") -> Optional[IAgent]:
        """
        Gets agent by name and version.
        """
        if name not in cls._agents:
            return None
        
        if version == "latest":
            # Get highest version
            versions = sorted(cls._agents[name].keys(), reverse=True)
            version = versions[0]
        
        return cls._agents[name].get(version)
    
    @classmethod
    def list_agents(cls) -> List[Dict]:
        """
        Lists all available agents with metadata.
        """
        agents = []
        for name, versions in cls._agents.items():
            for version, agent in versions.items():
                agents.append({
                    "name": name,
                    "version": version,
                    "description": agent.description,
                    "tools": [tool.name for tool in agent.tools],
                    "capabilities": agent.get_capabilities()
                })
        return agents
```

---

##### 4.2.2 Agent Capabilities & Discovery (2 days)

Add capability-based routing:

```python
class BaseAgent:
    """Enhanced base agent with capabilities."""
    
    def get_capabilities(self) -> List[str]:
        """
        Returns list of capabilities this agent supports.
        """
        return self.capabilities
    
    def can_handle(self, intent: str) -> float:
        """
        Returns confidence score (0-1) for handling this intent.
        """
        # Use semantic similarity or rule-based matching
        ...

# Usage in supervisor
async def route_to_best_agent(self, intent: str):
    """
    Finds best agent for intent based on capabilities.
    """
    agents = AgentRegistry.list_agents()
    
    # Score each agent
    scores = []
    for agent_info in agents:
        agent = AgentRegistry.get(agent_info["name"])
        confidence = agent.can_handle(intent)
        scores.append((agent, confidence))
    
    # Route to highest scoring agent
    best_agent, confidence = max(scores, key=lambda x: x[1])
    
    if confidence < 0.5:
        # No confident agent, use general fallback
        return AgentRegistry.get("general_agent")
    
    return best_agent
```

---

##### 4.2.3 Agent Performance Tracking (1 day)

Track agent-level metrics:

```python
# Metrics per agent
agent_invocations_total
agent_latency_seconds
agent_success_rate
agent_confidence_score
agent_tool_usage_count
```

---

## PHASE 5: Observability & Monitoring (2 weeks)

**Objetivo**: Observabilidad completa del sistema.

**Status Actual**: 80% - Basic monitoring, needs enhancement

### Sprint 5.1: Distributed Tracing (Week 11)

#### Tasks

##### 5.1.1 OpenTelemetry Integration (3 days)

**File**: Create `app/pc/infrastructure/tracing.py`

```python
from opentelemetry import trace
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor

def setup_tracing(app):
    """
    Sets up distributed tracing with Jaeger.
    """
    # Create tracer provider
    provider = TracerProvider()
    
    # Configure Jaeger exporter
    jaeger_exporter = JaegerExporter(
        agent_host_name="jaeger",
        agent_port=6831,
    )
    
    # Add span processor
    provider.add_span_processor(BatchSpanProcessor(jaeger_exporter))
    
    # Set as global
    trace.set_tracer_provider(provider)
    
    # Auto-instrument
    FastAPIInstrumentor.instrument_app(app)
    SQLAlchemyInstrumentor().instrument()
    RedisInstrumentor().instrument()
    
    logger.info("Distributed tracing enabled")

# Usage in main.py
tracer = trace.get_tracer(__name__)

async def process_message(ctx, payload: dict):
    with tracer.start_as_current_span("process_message") as span:
        span.set_attribute("user_id", payload["sender_id"])
        span.set_attribute("message_id", payload["message_id"])
        
        # Your processing logic
        ...
```

**docker-compose.yml** - Add Jaeger:
```yaml
jaeger:
  image: jaegertracing/all-in-one:latest
  ports:
    - "5775:5775/udp"
    - "6831:6831/udp"
    - "6832:6832/udp"
    - "5778:5778"
    - "16686:16686"  # UI
    - "14268:14268"
  environment:
    - COLLECTOR_ZIPKIN_HOST_PORT=:9411
```

---

##### 5.1.2 Custom Span Annotations (1 day)

Add detailed spans for key operations:

```python
# LLM calls
with tracer.start_as_current_span("llm_call") as span:
    span.set_attribute("model", "gpt-4o-mini")
    span.set_attribute("provider", "openai")
    span.set_attribute("tokens_sent", token_count)
    
    response = await llm.call(...)
    
    span.set_attribute("tokens_received", response.usage.total_tokens)
    span.set_attribute("latency_ms", response.latency)

# Database queries
with tracer.start_as_current_span("db_query") as span:
    span.set_attribute("query_type", "SELECT")
    span.set_attribute("table", "messages")
    ...

# Agent processing
with tracer.start_as_current_span("agent_process") as span:
    span.set_attribute("agent_name", agent.name)
    span.set_attribute("tools_used", tools_count)
    ...
```

---

##### 5.1.3 Trace Sampling Strategy (1 day)

Configure smart sampling:

```python
# Sample 100% of errors
# Sample 10% of successful requests
# Sample 100% of slow requests (> 5s)

from opentelemetry.sdk.trace.sampling import TraceIdRatioBased, ParentBased

class SmartSampler(Sampler):
    def should_sample(self, context, trace_id, name, attributes):
        # Always sample errors
        if attributes.get("error"):
            return Decision(sampled=True)
        
        # Always sample slow requests
        if attributes.get("duration_ms", 0) > 5000:
            return Decision(sampled=True)
        
        # 10% sampling for normal requests
        return TraceIdRatioBased(0.1).should_sample(...)
```

---

### Sprint 5.2: Enhanced Logging & Alerting (Week 12)

#### Tasks

##### 5.2.1 Structured Logging Enhancement (2 days)

**File**: Update [app/pc/infrastructure/logging_config.py](../../app/pc/infrastructure/logging_config.py)

```python
import structlog
from structlog.processors import JSONRenderer, TimeStamper, add_log_level

def configure_logging():
    """
    Enhanced structlog configuration with context.
    """
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            
            # Add trace context
            add_trace_context,
            
            # Add user context
            add_user_context,
            
            JSONRenderer()
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

def add_trace_context(logger, method_name, event_dict):
    """Adds trace ID to all logs."""
    span = trace.get_current_span()
    if span:
        ctx = span.get_span_context()
        event_dict["trace_id"] = format(ctx.trace_id, "032x")
        event_dict["span_id"] = format(ctx.span_id, "016x")
    return event_dict

def add_user_context(logger, method_name, event_dict):
    """Adds user context from request."""
    # Get from context var or request
    user_id = get_current_user_id()
    if user_id:
        event_dict["user_id"] = user_id
    return event_dict
```

**Log Aggregation** (ELK Stack):

```yaml
# docker-compose.yml
elasticsearch:
  image: docker.elastic.co/elasticsearch/elasticsearch:8.11.0
  environment:
    - discovery.type=single-node
    
logstash:
  image: docker.elastic.co/logstash/logstash:8.11.0
  volumes:
    - ./logstash.conf:/usr/share/logstash/pipeline/logstash.conf
    
kibana:
  image: docker.elastic.co/kibana/kibana:8.11.0
  ports:
    - "5601:5601"
```

---

##### 5.2.2 AlertManager Configuration (2 days)

**File**: Create `alertmanager.yml`

```yaml
global:
  resolve_timeout: 5m
  slack_api_url: 'YOUR_SLACK_WEBHOOK'

route:
  group_by: ['alertname', 'severity']
  group_wait: 10s
  group_interval: 10s
  repeat_interval: 12h
  receiver: 'slack-critical'
  
  routes:
    - match:
        severity: critical
      receiver: 'pagerduty'
    
    - match:
        severity: warning
      receiver: 'slack-warnings'
    
    - match:
        severity: info
      receiver: 'email'

receivers:
  - name: 'slack-critical'
    slack_configs:
      - channel: '#alerts-critical'
        title: '🚨 Critical Alert'
        text: '{{ range .Alerts }}{{ .Annotations.description }}{{ end }}'
  
  - name: 'pagerduty'
    pagerduty_configs:
      - service_key: YOUR_PAGERDUTY_KEY
  
  - name: 'email'
    email_configs:
      - to: 'ops-team@company.com'
```

**Alert Rules** (`prometheus_alerts.yml`):

```yaml
groups:
  - name: system_alerts
    interval: 30s
    rules:
      # High error rate
      - alert: HighErrorRate
        expr: rate(http_requests_total{status=~"5.."}[5m]) > 0.05
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "High error rate detected"
          description: "Error rate is {{ $value }}% for the last 5 minutes"
      
      # Queue depth
      - alert: QueueBacklog
        expr: arq_queue_depth > 1000
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Queue backlog detected"
      
      # LLM failures
      - alert: LLMFailures
        expr: rate(llm_calls_total{status="failure"}[10m]) > 0.1
        for: 3m
        labels:
          severity: critical
        annotations:
          summary: "High LLM failure rate"
      
      # Database connection issues
      - alert: DatabaseDown
        expr: up{job="postgres"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Database is down"
```

---

##### 5.2.3 Health Check System (1 day)

**File**: Create `app/pc/api/v1/health/router.py`

```python
from fastapi import APIRouter, status
from datetime import datetime

router = APIRouter(prefix="/health", tags=["Health"])

@router.get("/")
async def health_check():
    """
    Basic health check - returns 200 if service is up.
    """
    return {"status": "healthy", "timestamp": datetime.utcnow()}

@router.get("/ready")
async def readiness_check():
    """
    Readiness check - verifies all dependencies.
    """
    checks = {
        "postgres": await check_postgres(),
        "redis": await check_redis(),
        "clickhouse": await check_clickhouse(),
        "qdrant": await check_qdrant(),
        "openai": await check_openai_api(),
    }
    
    all_healthy = all(checks.values())
    
    return {
        "status": "ready" if all_healthy else "not_ready",
        "checks": checks,
        "timestamp": datetime.utcnow()
    }, status.HTTP_200_OK if all_healthy else status.HTTP_503_SERVICE_UNAVAILABLE

async def check_postgres():
    try:
        async with AsyncSession() as session:
            await session.execute("SELECT 1")
        return True
    except:
        return False

# Similar for other services...
```

---

## PHASE 6: Security & Compliance (2 weeks)

**Objetivo**: Sistema seguro con validación completa y cumplimiento normativo.

**Status Actual**: 60% - Basic security, needs enhancement

### Sprint 6.1: Authentication & Authorization (Week 13)

#### Tasks

##### 6.1.1 HMAC Webhook Validation (2 days)

**File**: Create `app/pc/infrastructure/security/webhook_validator.py`

```python
import hmac
import hashlib
from fastapi import HTTPException, Request

class WebhookValidator:
    """
    Validates incoming webhooks using HMAC signatures.
    """
    
    def __init__(self):
        self.secrets = {
            "whatsapp": os.getenv("WHATSAPP_WEBHOOK_SECRET"),
            "telegram": os.getenv("TELEGRAM_WEBHOOK_SECRET"),
            "twilio": os.getenv("TWILIO_AUTH_TOKEN")
        }
    
    async def validate_signature(
        self,
        request: Request,
        channel: str,
        signature_header: str
    ) -> bool:
        """
        Validates HMAC signature from webhook provider.
        """
        secret = self.secrets.get(channel)
        if not secret:
            logger.error(f"No secret configured for channel: {channel}")
            raise HTTPException(status_code=500, detail="Configuration error")
        
        # Read body
        body = await request.body()
        
        # Calculate expected signature
        expected_signature = hmac.new(
            secret.encode(),
            body,
            hashlib.sha256
        ).hexdigest()
        
        # Get provided signature (remove prefix if present)
        provided_signature = signature_header.replace("sha256=", "")
        
        # Constant-time comparison
        is_valid = hmac.compare_digest(expected_signature, provided_signature)
        
        if not is_valid:
            logger.warning(f"Invalid webhook signature for {channel}")
            raise HTTPException(status_code=401, detail="Invalid signature")
        
        logger.info(f"Webhook signature validated for {channel}")
        return True

# Usage in router
@router.post("/webhook/whatsapp")
async def whatsapp_webhook(request: Request, x_hub_signature: str = Header(None)):
    """WhatsApp webhook with signature validation."""
    
    validator = WebhookValidator()
    await validator.validate_signature(request, "whatsapp", x_hub_signature)
    
    # Process webhook
    ...
```

**Acceptance Criteria**:
- [ ] Validates all incoming webhooks
- [ ] Rejects invalid signatures (401)
- [ ] Logs validation failures
- [ ] Metric: `webhook_validation_failures_total`

---

##### 6.1.2 API Key Management (2 days)

**File**: Create `app/pc/infrastructure/security/api_keys.py`

```python
from typing import Optional
import secrets

class APIKeyManager:
    """
    Manages API keys for clients accessing the platform.
    """
    
    @staticmethod
    def generate_api_key(client_id: str) -> str:
        """
        Generates secure API key for client.
        Format: agentsys_[32_random_chars]
        """
        random_part = secrets.token_urlsafe(32)
        api_key = f"agentsys_{random_part}"
        
        # Store in database with hash
        hashed_key = hashlib.sha256(api_key.encode()).hexdigest()
        
        # Save to database
        async with AsyncSession() as session:
            db_key = APIKey(
                client_id=client_id,
                key_hash=hashed_key,
                created_at=datetime.utcnow(),
                expires_at=datetime.utcnow() + timedelta(days=365),
                is_active=True
            )
            session.add(db_key)
            await session.commit()
        
        return api_key  # Return only once
    
    @staticmethod
    async def validate_api_key(api_key: str) -> Optional[str]:
        """
        Validates API key and returns client_id if valid.
        """
        hashed_key = hashlib.sha256(api_key.encode()).hexdigest()
        
        async with AsyncSession() as session:
            result = await session.execute(
                select(APIKey)
                .where(APIKey.key_hash == hashed_key)
                .where(APIKey.is_active == True)
                .where(APIKey.expires_at > datetime.utcnow())
            )
            
            db_key = result.scalar_one_or_none()
            
            if not db_key:
                return None
            
            # Update last_used_at
            db_key.last_used_at = datetime.utcnow()
            await session.commit()
            
            return db_key.client_id

# FastAPI dependency
async def get_current_client(
    api_key: str = Header(None, alias="X-API-Key")
) -> str:
    """
    FastAPI dependency for API key authentication.
    """
    if not api_key:
        raise HTTPException(status_code=401, detail="API key required")
    
    client_id = await APIKeyManager.validate_api_key(api_key)
    
    if not client_id:
        raise HTTPException(status_code=401, detail="Invalid API key")
    
    return client_id

# Usage
@router.post("/api/v1/messages")
async def send_message(
    payload: MessagePayload,
    client_id: str = Depends(get_current_client)
):
    """Protected endpoint requiring API key."""
    ...
```

---

##### 6.1.3 Role-Based Access Control (RBAC) (1 day)

**File**: Create `app/pc/infrastructure/security/rbac.py`

```python
from enum import Enum

class Role(Enum):
    ADMIN = "admin"
    DEVELOPER = "developer"
    ANALYST = "analyst"
    VIEWER = "viewer"

class Permission(Enum):
    READ_ANALYTICS = "read:analytics"
    WRITE_CONFIG = "write:config"
    MANAGE_AGENTS = "manage:agents"
    VIEW_LOGS = "view:logs"

ROLE_PERMISSIONS = {
    Role.ADMIN: [
        Permission.READ_ANALYTICS,
        Permission.WRITE_CONFIG,
        Permission.MANAGE_AGENTS,
        Permission.VIEW_LOGS
    ],
    Role.DEVELOPER: [
        Permission.READ_ANALYTICS,
        Permission.MANAGE_AGENTS,
        Permission.VIEW_LOGS
    ],
    Role.ANALYST: [
        Permission.READ_ANALYTICS,
        Permission.VIEW_LOGS
    ],
    Role.VIEWER: [
        Permission.VIEW_LOGS
    ]
}

def require_permission(permission: Permission):
    """
    Decorator to protect endpoints with permission check.
    """
    def decorator(func):
        async def wrapper(*args, **kwargs):
            client_id = kwargs.get("client_id")
            
            # Get client's role from database
            role = await get_client_role(client_id)
            
            # Check permission
            if permission not in ROLE_PERMISSIONS[role]:
                raise HTTPException(
                    status_code=403,
                    detail=f"Permission denied: {permission.value}"
                )
            
            return await func(*args, **kwargs)
        
        return wrapper
    return decorator

# Usage
@router.get("/admin/config")
@require_permission(Permission.WRITE_CONFIG)
async def update_config(client_id: str = Depends(get_current_client)):
    """Only admins can access."""
    ...
```

---

### Sprint 6.2: Data Privacy & Encryption (Week 14)

#### Tasks

##### 6.2.1 PII Detection & Redaction (3 days)

**File**: Create `app/pc/services/privacy/pii_detector.py`

```python
import re
from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine

class PIIDetector:
    """
    Detects and redacts PII (Personally Identifiable Information).
    """
    
    def __init__(self):
        self.analyzer = AnalyzerEngine()
        self.anonymizer = AnonymizerEngine()
        
        # Custom patterns
        self.patterns = {
            "credit_card": r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b",
            "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
            "phone": r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b"
        }
    
    async def detect_pii(self, text: str) -> List[Dict]:
        """
        Detects PII entities in text.
        """
        # Use Presidio for entity detection
        results = self.analyzer.analyze(
            text=text,
            language="en",
            entities=[
                "PHONE_NUMBER",
                "EMAIL_ADDRESS",
                "CREDIT_CARD",
                "US_SSN",
                "PERSON",
                "LOCATION"
            ]
        )
        
        return [
            {
                "type": result.entity_type,
                "start": result.start,
                "end": result.end,
                "score": result.score,
                "text": text[result.start:result.end]
            }
            for result in results
        ]
    
    async def redact_pii(self, text: str) -> str:
        """
        Redacts PII from text.
        """
        results = self.analyzer.analyze(text=text, language="en")
        
        # Anonymize
        anonymized = self.anonymizer.anonymize(
            text=text,
            analyzer_results=results
        )
        
        return anonymized.text
    
    async def mask_sensitive_data(self, message: dict) -> dict:
        """
        Masks sensitive data in message before logging/analytics.
        """
        content = message.get("content", "")
        
        # Detect PII
        pii_entities = await self.detect_pii(content)
        
        if pii_entities:
            # Redact
            content = await self.redact_pii(content)
            
            # Track that we masked data
            message["metadata"]["pii_masked"] = True
            message["metadata"]["pii_types"] = [e["type"] for e in pii_entities]
        
        message["content"] = content
        return message

# Integration in processing worker
async def process_message(ctx, payload: dict):
    # Before logging or storing
    pii_detector = PIIDetector()
    payload = await pii_detector.mask_sensitive_data(payload)
    
    # Now safe to log/store
    logger.info("Processing message", message=payload)
    ...
```

**Acceptance Criteria**:
- [ ] Detects credit cards, SSN, phone numbers, emails
- [ ] Redacts PII before storing in databases
- [ ] Tracks PII masking in metadata
- [ ] Configurable per client (some may want to keep PII)

---

##### 6.2.2 Encryption at Rest (2 days)

**File**: Create `app/pc/infrastructure/security/encryption.py`

```python
from cryptography.fernet import Fernet
import base64

class EncryptionService:
    """
    Encrypts sensitive data at rest.
    """
    
    def __init__(self):
        # Load encryption key from secure storage (AWS KMS, HashiCorp Vault, etc.)
        key = os.getenv("ENCRYPTION_KEY")
        if not key:
            # Generate new key (do this once, store securely)
            key = Fernet.generate_key()
        
        self.cipher = Fernet(key)
    
    def encrypt(self, data: str) -> str:
        """
        Encrypts data.
        Returns base64-encoded encrypted string.
        """
        encrypted = self.cipher.encrypt(data.encode())
        return base64.b64encode(encrypted).decode()
    
    def decrypt(self, encrypted_data: str) -> str:
        """
        Decrypts data.
        """
        decoded = base64.b64decode(encrypted_data.encode())
        decrypted = self.cipher.decrypt(decoded)
        return decrypted.decode()

# SQLAlchemy custom type for encrypted fields
from sqlalchemy import TypeDecorator, String

class EncryptedString(TypeDecorator):
    """
    SQLAlchemy type for automatic encryption/decryption.
    """
    impl = String
    cache_ok = True
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.encryptor = EncryptionService()
    
    def process_bind_param(self, value, dialect):
        """Encrypt on write."""
        if value is not None:
            return self.encryptor.encrypt(value)
        return value
    
    def process_result_value(self, value, dialect):
        """Decrypt on read."""
        if value is not None:
            return self.encryptor.decrypt(value)
        return value

# Usage in models
class User(Base):
    __tablename__ = "users"
    
    id = Column(String, primary_key=True)
    name = Column(String)
    phone = Column(EncryptedString(255))  # Auto-encrypted
    email = Column(EncryptedString(255))  # Auto-encrypted
```

---

##### 6.2.3 GDPR Compliance Tools (2 days)

**File**: Create `app/pc/services/compliance/gdpr.py`

```python
class GDPRComplianceService:
    """
    Handles GDPR compliance requirements.
    """
    
    async def export_user_data(self, user_id: str) -> dict:
        """
        Exports all data for a user (GDPR Article 20 - Data Portability).
        """
        async with AsyncSession() as session:
            # Collect all user data
            messages = await session.execute(
                select(Message).where(Message.user_id == user_id)
            )
            
            conversations = await session.execute(
                select(Conversation).where(Conversation.user_id == user_id)
            )
            
            # Also from ClickHouse
            analytics_data = await clickhouse.fetch(
                "SELECT * FROM analytics_basic WHERE user_id = %(user_id)s",
                {"user_id": user_id}
            )
            
            return {
                "user_id": user_id,
                "exported_at": datetime.utcnow().isoformat(),
                "messages": [msg.to_dict() for msg in messages.scalars()],
                "conversations": [conv.to_dict() for conv in conversations.scalars()],
                "analytics": analytics_data,
                "format": "JSON"
            }
    
    async def delete_user_data(self, user_id: str, reason: str = "user_request"):
        """
        Permanently deletes all user data (GDPR Article 17 - Right to be Forgotten).
        """
        logger.info(f"GDPR deletion initiated for user {user_id}, reason: {reason}")
        
        async with AsyncSession() as session:
            # Delete from Postgres
            await session.execute(
                delete(Message).where(Message.user_id == user_id)
            )
            await session.execute(
                delete(Conversation).where(Conversation.user_id == user_id)
            )
            await session.commit()
        
        # Delete from ClickHouse
        await clickhouse.execute(
            "ALTER TABLE analytics_basic DELETE WHERE user_id = %(user_id)s",
            {"user_id": user_id}
        )
        
        await clickhouse.execute(
            "ALTER TABLE messages_log DELETE WHERE user_id = %(user_id)s",
            {"user_id": user_id}
        )
        
        # Delete from Redis (sessions, cache)
        await redis.delete(f"session:{user_id}")
        await redis.delete(f"context:{user_id}:*")
        
        # Delete from Qdrant (vectors)
        await qdrant_client.delete(
            collection_name="conversations",
            points_selector={"filter": {"user_id": user_id}}
        )
        
        # Log deletion (retain for legal purposes - 30 days)
        await session.execute(
            insert(DeletionLog).values(
                user_id=user_id,
                deleted_at=datetime.utcnow(),
                reason=reason
            )
        )
        
        logger.info(f"GDPR deletion completed for user {user_id}")
    
    async def anonymize_user_data(self, user_id: str):
        """
        Anonymizes user data (alternative to deletion for analytics).
        """
        # Replace user_id with hashed version
        hashed_id = hashlib.sha256(user_id.encode()).hexdigest()
        
        # Update all tables
        async with AsyncSession() as session:
            await session.execute(
                update(Message)
                .where(Message.user_id == user_id)
                .values(user_id=hashed_id)
            )
            # ... update other tables
        
        logger.info(f"User {user_id} anonymized as {hashed_id}")
```

**API Endpoints**:
```python
@router.get("/gdpr/export/{user_id}")
async def export_user_data(user_id: str):
    """User data export for GDPR compliance."""
    service = GDPRComplianceService()
    data = await service.export_user_data(user_id)
    return JSONResponse(content=data)

@router.delete("/gdpr/delete/{user_id}")
async def delete_user_data(user_id: str, reason: str):
    """Delete all user data (Right to be Forgotten)."""
    service = GDPRComplianceService()
    await service.delete_user_data(user_id, reason)
    return {"message": "User data deleted successfully"}
```

---

## PHASE 7: Testing & Quality Assurance (2 weeks)

**Objetivo**: Cobertura de tests completa y CI/CD robusto.

**Status Actual**: 30% - Some tests, needs expansion

### Sprint 7.1: Unit & Integration Tests (Week 15)

#### Tasks

##### 7.1.1 Unit Test Suite (3 days)

**File Structure**:
```
tests/
├── unit/
│   ├── test_agents.py
│   ├── test_tools.py
│   ├── test_context_strategies.py
│   ├── test_analytics_service.py
│   └── test_token_counter.py
├── integration/
│   ├── test_message_flow.py
│   ├── test_supervisor.py
│   └── test_analytics_pipeline.py
└── e2e/
    ├── test_restaurant_flow.py
    └── test_api_endpoints.py
```

**Example**: [tests/unit/test_context_strategies.py](../../tests/unit/test_context_strategies.py)

```python
import pytest
from app.pc.services.context.strategies import (
    FullContextStrategy,
    ProgressiveSummaryStrategy,
    AggressiveSummaryStrategy,
    SlidingWindowStrategy
)

@pytest.fixture
def sample_messages():
    """Generate test conversation."""
    return [
        {"role": "user", "content": f"Message {i}"}
        for i in range(100)
    ]

@pytest.mark.asyncio
async def test_full_context_strategy(sample_messages):
    """Test full context strategy with small conversations."""
    strategy = FullContextStrategy()
    
    # Should keep all messages under 4K tokens
    optimized = await strategy.optimize(sample_messages[:10], token_count=500)
    
    assert len(optimized) == 10
    assert optimized == sample_messages[:10]

@pytest.mark.asyncio
async def test_progressive_summary_strategy(sample_messages):
    """Test progressive summary with medium conversations."""
    strategy = ProgressiveSummaryStrategy()
    
    # 6K tokens: should summarize older, keep 10 recent
    optimized = await strategy.optimize(sample_messages, token_count=6000)
    
    assert len(optimized) <= 11  # 1 summary + 10 recent
    assert optimized[-10:] == sample_messages[-10:]  # Recent messages intact
    assert optimized[0]["role"] == "system"  # Summary message

@pytest.mark.asyncio
async def test_aggressive_summary_strategy(sample_messages):
    """Test aggressive summary with large conversations."""
    strategy = AggressiveSummaryStrategy()
    
    # 12K tokens: aggressive compression
    optimized = await strategy.optimize(sample_messages, token_count=12000)
    
    assert len(optimized) <= 6  # 1 summary + 5 recent
    assert optimized[0]["metadata"]["compression_ratio"] == 0.7

@pytest.mark.asyncio
async def test_sliding_window_strategy(sample_messages):
    """Test sliding window with very large conversations."""
    strategy = SlidingWindowStrategy()
    
    # 20K tokens: only keep last 20 messages
    optimized = await strategy.optimize(sample_messages, token_count=20000)
    
    assert len(optimized) == 20
    assert optimized == sample_messages[-20:]

@pytest.mark.parametrize("token_count,expected_strategy", [
    (2000, "FullContextStrategy"),
    (5000, "ProgressiveSummaryStrategy"),
    (10000, "AggressiveSummaryStrategy"),
    (20000, "SlidingWindowStrategy"),
])
async def test_context_optimizer_selection(token_count, expected_strategy):
    """Test that optimizer selects correct strategy."""
    from app.pc.services.context.context_optimizer import ContextOptimizer
    
    optimizer = ContextOptimizer()
    messages = generate_messages(token_count)
    
    optimized = await optimizer.optimize(messages)
    
    # Check that correct strategy was used (via logs or metrics)
    assert optimizer.last_strategy == expected_strategy
```

**Run tests**:
```bash
pytest tests/unit/ -v --cov=app --cov-report=html
```

---

##### 7.1.2 Integration Tests (2 days)

**File**: [tests/integration/test_message_flow.py](../../tests/integration/test_message_flow.py)

```python
import pytest
from fastapi.testclient import TestClient
from app.pc.main import app
import asyncio

@pytest.fixture
def client():
    """FastAPI test client."""
    return TestClient(app)

@pytest.fixture
async def redis_client():
    """Redis test client."""
    return await get_test_redis()

@pytest.fixture
async def db_session():
    """Database test session."""
    return await get_test_db_session()

@pytest.mark.asyncio
async def test_end_to_end_message_flow(client, redis_client, db_session):
    """
    Test complete message flow:
    Ingress → Queue → Worker → Supervisor → Agent → Response
    """
    # 1. Send message via API
    response = client.post("/api/v1/generic", json={
        "sender_id": "test_user",
        "message_id": "msg_123",
        "payload": {
            "message": "I want to make a reservation for 2 people at 7pm"
        },
        "metadata": {
            "channel_type": "test"
        }
    })
    
    assert response.status_code == 200
    assert response.json()["status"] == "queued"
    
    # 2. Verify job enqueued
    job = await redis_client.get("job:msg_123")
    assert job is not None
    
    # 3. Wait for worker to process
    await asyncio.sleep(5)
    
    # 4. Verify conversation created in DB
    conversation = await db_session.execute(
        select(Conversation).where(Conversation.user_id == "test_user")
    )
    assert conversation.scalar_one_or_none() is not None
    
    # 5. Verify analytics triggered
    analytics_result = await clickhouse.fetchrow(
        "SELECT * FROM analytics_basic WHERE user_id = 'test_user'"
    )
    assert analytics_result is not None
    assert analytics_result["sentiment"] in ["positive", "neutral", "negative"]

@pytest.mark.asyncio
async def test_llm_fallback_mechanism(client):
    """
    Test that LLM fallback works when primary fails.
    """
    # Mock OpenAI failure
    with mock.patch("openai.ChatCompletion.create", side_effect=Exception("API Error")):
        # Should fall back to Gemini
        response = await supervisor.process_message("test message")
        
        assert response is not None
        assert "gemini" in response.metadata["model"]

@pytest.mark.asyncio
async def test_priority_queue_ordering(redis_client):
    """
    Test that critical jobs are processed before standard jobs.
    """
    # Enqueue standard job
    await redis_client.enqueue_job(
        "process_message",
        payload={"priority": "standard"},
        _queue_name="standard_queue"
    )
    
    # Enqueue critical job (after standard)
    await redis_client.enqueue_job(
        "process_message",
        payload={"priority": "critical"},
        _queue_name="critical_queue"
    )
    
    # Wait for processing
    await asyncio.sleep(2)
    
    # Critical should be processed first
    # Verify via timestamps in database
    ...
```

---

##### 7.1.3 E2E Test Scenarios (2 days)

**File**: [tests/e2e/test_restaurant_flow.py](../../tests/e2e/test_restaurant_flow.py)

```python
@pytest.mark.e2e
@pytest.mark.asyncio
async def test_complete_reservation_flow():
    """
    Complete user journey: greet → query menu → make reservation → confirm.
    """
    client = TestClient(app)
    user_id = "e2e_test_user"
    
    # 1. Greeting
    response = client.post("/api/v1/generic", json={
        "sender_id": user_id,
        "message_id": "msg_1",
        "payload": {"message": "Hello"}
    })
    assert response.status_code == 200
    await asyncio.sleep(2)
    
    # 2. Query menu
    response = client.post("/api/v1/generic", json={
        "sender_id": user_id,
        "message_id": "msg_2",
        "payload": {"message": "What's on the menu?"}
    })
    assert response.status_code == 200
    await asyncio.sleep(2)
    
    # 3. Make reservation
    response = client.post("/api/v1/generic", json={
        "sender_id": user_id,
        "message_id": "msg_3",
        "payload": {"message": "I want to book a table for 4 people at 8pm tomorrow"}
    })
    assert response.status_code == 200
    await asyncio.sleep(5)  # Longer wait for tool execution
    
    # 4. Verify reservation created
    async with AsyncSession() as session:
        reservation = await session.execute(
            select(Reservation).where(Reservation.user_id == user_id)
        )
        reservation = reservation.scalar_one_or_none()
        
        assert reservation is not None
        assert reservation.guests == 4
        assert reservation.status == "confirmed"
    
    # 5. Verify analytics captured success
    analytics = await clickhouse.fetchrow(
        f"SELECT * FROM analytics_basic WHERE user_id = '{user_id}' ORDER BY timestamp DESC LIMIT 1"
    )
    assert analytics["success"] is True
    assert analytics["sentiment"] in ["positive", "neutral"]
```

---

### Sprint 7.2: Load Testing & CI/CD (Week 16)

#### Tasks

##### 7.2.1 Load Testing with Locust (3 days)

**File**: Create `tests/load/locustfile.py`

```python
from locust import HttpUser, task, between
import random

class AgentSystemUser(HttpUser):
    """
    Simulates user behavior for load testing.
    """
    wait_time = between(1, 3)  # Wait 1-3s between requests
    
    def on_start(self):
        """Initialize user session."""
        self.user_id = f"load_test_user_{random.randint(1000, 9999)}"
        self.message_count = 0
    
    @task(weight=3)
    def send_simple_message(self):
        """Send simple query (70% of traffic)."""
        messages = [
            "Hello",
            "What time do you open?",
            "Do you have vegetarian options?",
            "How much is a reservation?"
        ]
        
        self.client.post("/api/v1/generic", json={
            "sender_id": self.user_id,
            "message_id": f"msg_{self.message_count}",
            "payload": {
                "message": random.choice(messages)
            },
            "metadata": {
                "channel_type": "api"
            }
        }, headers={
            "X-API-Key": "agentsys_test_key"
        })
        
        self.message_count += 1
    
    @task(weight=1)
    def make_reservation(self):
        """Make reservation (30% of traffic)."""
        self.client.post("/api/v1/generic", json={
            "sender_id": self.user_id,
            "message_id": f"msg_{self.message_count}",
            "payload": {
                "message": f"I want to book a table for {random.randint(2, 8)} people at {random.randint(6, 10)}pm tomorrow"
            },
            "metadata": {
                "channel_type": "api"
            }
        }, headers={
            "X-API-Key": "agentsys_test_key"
        })
        
        self.message_count += 1
    
    @task(weight=1)
    def query_analytics(self):
        """Query analytics endpoint."""
        self.client.get("/api/v1/analytics/summary?period=1h", headers={
            "X-API-Key": "agentsys_test_key"
        })
```

**Run load test**:
```bash
# Start with 100 users, ramp up to 1000
locust -f tests/load/locustfile.py \
    --host=http://localhost:8000 \
    --users=1000 \
    --spawn-rate=50 \
    --run-time=10m \
    --html=reports/load_test.html
```

**Performance Targets**:
- 95th percentile response time: < 2s
- Throughput: 1000 requests/sec
- Error rate: < 1%
- Queue depth: < 100

---

##### 7.2.2 CI/CD Pipeline (2 days)

**File**: Create `.github/workflows/ci.yml`

```yaml
name: CI/CD Pipeline

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    
    services:
      postgres:
        image: postgres:15
        env:
          POSTGRES_DB: test_db
          POSTGRES_USER: test_user
          POSTGRES_PASSWORD: test_pass
        ports:
          - 5432:5432
      
      redis:
        image: redis:7
        ports:
          - 6379:6379
    
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install pytest pytest-cov pytest-asyncio
      
      - name: Run unit tests
        run: |
          pytest tests/unit/ -v --cov=app --cov-report=xml
      
      - name: Run integration tests
        run: |
          pytest tests/integration/ -v
      
      - name: Upload coverage
        uses: codecov/codecov-action@v3
        with:
          file: ./coverage.xml
      
      - name: Lint with flake8
        run: |
          pip install flake8
          flake8 app/ --max-line-length=120
      
      - name: Type check with mypy
        run: |
          pip install mypy
          mypy app/ --ignore-missing-imports
  
  build:
    needs: test
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    
    steps:
      - uses: actions/checkout@v3
      
      - name: Build Docker image
        run: |
          docker build -t agent-system:${{ github.sha }} .
      
      - name: Push to registry
        run: |
          echo ${{ secrets.DOCKER_PASSWORD }} | docker login -u ${{ secrets.DOCKER_USERNAME }} --password-stdin
          docker tag agent-system:${{ github.sha }} myregistry/agent-system:latest
          docker push myregistry/agent-system:latest
  
  deploy:
    needs: build
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    
    steps:
      - name: Deploy to production
        run: |
          # Trigger deployment (e.g., to Kubernetes)
          kubectl set image deployment/agent-system agent-system=myregistry/agent-system:latest
```

---

##### 7.2.3 Pre-commit Hooks (1 day)

**File**: Create `.pre-commit-config.yaml`

```yaml
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.5.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-added-large-files
      - id: check-json
  
  - repo: https://github.com/psf/black
    rev: 23.12.0
    hooks:
      - id: black
        language_version: python3.11
  
  - repo: https://github.com/PyCQA/flake8
    rev: 6.1.0
    hooks:
      - id: flake8
        args: [--max-line-length=120]
  
  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.7.1
    hooks:
      - id: mypy
        additional_dependencies: [types-all]
  
  - repo: local
    hooks:
      - id: pytest-unit
        name: pytest-unit
        entry: pytest tests/unit/ -v
        language: system
        pass_filenames: false
        always_run: true
```

**Install**:
```bash
pip install pre-commit
pre-commit install
```

---

## PHASE 8: Performance & Optimization (2 weeks)

**Objetivo**: Sistema optimizado para alta escala y bajo costo.

**Status Actual**: 70% - Works but needs optimization

### Sprint 8.1: Database Optimization (Week 17)

#### Tasks

##### 8.1.1 Query Optimization (2 days)

**File**: Create `scripts/optimize_queries.py`

```python
class QueryOptimizer:
    """
    Analyzes and optimizes database queries.
    """
    
    async def analyze_slow_queries(self):
        """
        Identifies slow queries from Postgres logs.
        """
        async with AsyncSession() as session:
            # Enable slow query logging
            await session.execute("ALTER SYSTEM SET log_min_duration_statement = 1000")  # 1s
            await session.execute("SELECT pg_reload_conf()")
            
            # Analyze queries
            slow_queries = await session.execute("""
                SELECT
                    query,
                    mean_exec_time,
                    calls,
                    total_exec_time
                FROM pg_stat_statements
                WHERE mean_exec_time > 1000
                ORDER BY total_exec_time DESC
                LIMIT 20
            """)
            
            return slow_queries.fetchall()
    
    async def add_missing_indexes(self):
        """
        Suggests and creates missing indexes.
        """
        # Messages table
        await session.execute("""
            CREATE INDEX IF NOT EXISTS idx_messages_user_created
            ON messages(user_id, created_at DESC)
        """)
        
        # Conversations table
        await session.execute("""
            CREATE INDEX IF NOT EXISTS idx_conversations_user_status
            ON conversations(user_id, status, started_at DESC)
        """)
        
        # Composite index for common query
        await session.execute("""
            CREATE INDEX IF NOT EXISTS idx_messages_conversation_role
            ON messages(conversation_id, role, created_at)
        """)
        
        logger.info("Added missing indexes")
    
    async def optimize_clickhouse_tables(self):
        """
        Optimizes ClickHouse tables.
        """
        clickhouse = get_clickhouse_client()
        
        # Merge parts
        await clickhouse.execute("OPTIMIZE TABLE analytics_basic FINAL")
        await clickhouse.execute("OPTIMIZE TABLE messages_log FINAL")
        
        # Update partitions
        await clickhouse.execute("""
            ALTER TABLE analytics_basic
            MODIFY TTL timestamp + INTERVAL 90 DAY
        """)
        
        logger.info("ClickHouse tables optimized")
```

**Run monthly**:
```python
cron_jobs = [
    cron(QueryOptimizer().optimize_clickhouse_tables, day=1, hour=4)
]
```

---

##### 8.1.2 Connection Pooling (1 day)

**File**: Update [app/pc/infrastructure/database.py](../../app/pc/infrastructure/database.py)

```python
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool, QueuePool

# Optimized engine configuration
engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    poolclass=QueuePool,
    pool_size=20,  # Maintain 20 connections
    max_overflow=10,  # Allow 10 extra connections during spikes
    pool_pre_ping=True,  # Check connection health before using
    pool_recycle=3600,  # Recycle connections every hour
    connect_args={
        "server_settings": {
            "application_name": "agent_system",
            "jit": "off"  # Disable JIT for predictable performance
        },
        "command_timeout": 60,
        "timeout": 10
    }
)

# Async session factory
AsyncSessionLocal = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# Context manager for sessions
@contextlib.asynccontextmanager
async def get_db_session():
    """Provides database session with automatic cleanup."""
    session = AsyncSessionLocal()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()
```

---

##### 8.1.3 Read Replicas (2 days)

**File**: Create `app/pc/infrastructure/database_router.py`

```python
class DatabaseRouter:
    """
    Routes read queries to replicas, writes to primary.
    """
    
    def __init__(self):
        self.primary_engine = create_async_engine(PRIMARY_DB_URL)
        self.replica_engines = [
            create_async_engine(REPLICA_1_URL),
            create_async_engine(REPLICA_2_URL)
        ]
        self.replica_index = 0
    
    def get_engine(self, operation: str):
        """
        Returns appropriate engine based on operation.
        """
        if operation in ["insert", "update", "delete"]:
            return self.primary_engine
        else:  # SELECT
            # Round-robin across replicas
            engine = self.replica_engines[self.replica_index]
            self.replica_index = (self.replica_index + 1) % len(self.replica_engines)
            return engine

# Usage
router = DatabaseRouter()

async def read_messages(user_id: str):
    """Read from replica."""
    engine = router.get_engine("select")
    async with AsyncSession(engine) as session:
        return await session.execute(
            select(Message).where(Message.user_id == user_id)
        )

async def create_message(message_data: dict):
    """Write to primary."""
    engine = router.get_engine("insert")
    async with AsyncSession(engine) as session:
        message = Message(**message_data)
        session.add(message)
        await session.commit()
```

---

### Sprint 8.2: Caching Strategy (Week 18)

#### Tasks

##### 8.2.1 Multi-Level Cache (3 days)

**File**: Create `app/pc/infrastructure/cache.py`

```python
from functools import wraps
import pickle

class MultiLevelCache:
    """
    L1: In-memory (fast, limited)
    L2: Redis (medium speed, larger)
    L3: Database (slow, unlimited)
    """
    
    def __init__(self):
        self.l1_cache = {}  # In-memory dict
        self.l1_max_size = 1000
        self.redis = get_redis_client()
    
    async def get(self, key: str):
        """
        Gets value from cache (tries L1 → L2 → L3).
        """
        # Try L1 (in-memory)
        if key in self.l1_cache:
            logger.debug(f"Cache HIT (L1): {key}")
            return self.l1_cache[key]
        
        # Try L2 (Redis)
        redis_value = await self.redis.get(f"cache:{key}")
        if redis_value:
            logger.debug(f"Cache HIT (L2): {key}")
            # Promote to L1
            value = pickle.loads(redis_value)
            self._set_l1(key, value)
            return value
        
        # Cache MISS
        logger.debug(f"Cache MISS: {key}")
        return None
    
    async def set(self, key: str, value: any, ttl: int = 3600):
        """
        Sets value in all cache levels.
        """
        # Set in L1
        self._set_l1(key, value)
        
        # Set in L2 (Redis)
        await self.redis.setex(
            f"cache:{key}",
            ttl,
            pickle.dumps(value)
        )
    
    def _set_l1(self, key: str, value: any):
        """Sets value in L1 cache with LRU eviction."""
        if len(self.l1_cache) >= self.l1_max_size:
            # Evict oldest
            self.l1_cache.pop(next(iter(self.l1_cache)))
        
        self.l1_cache[key] = value
    
    async def invalidate(self, key: str):
        """Invalidates cache entry."""
        # Remove from L1
        self.l1_cache.pop(key, None)
        
        # Remove from L2
        await self.redis.delete(f"cache:{key}")

# Decorator for caching function results
def cached(ttl: int = 3600, key_prefix: str = ""):
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            cache = MultiLevelCache()
            
            # Generate cache key
            key_parts = [key_prefix, func.__name__] + [str(arg) for arg in args]
            cache_key = ":".join(key_parts)
            
            # Try cache
            cached_result = await cache.get(cache_key)
            if cached_result is not None:
                return cached_result
            
            # Execute function
            result = await func(*args, **kwargs)
            
            # Cache result
            await cache.set(cache_key, result, ttl)
            
            return result
        
        return wrapper
    return decorator

# Usage
@cached(ttl=300, key_prefix="agent")
async def get_agent_config(agent_name: str):
    """Cached agent config retrieval."""
    async with AsyncSession() as session:
        config = await session.execute(
            select(AgentConfig).where(AgentConfig.name == agent_name)
        )
        return config.scalar_one_or_none()
```

---

##### 8.2.2 Cache Warming (1 day)

**File**: Create `scripts/cache_warmer.py`

```python
async def warm_cache():
    """
    Pre-loads frequently accessed data into cache.
    Runs on startup and daily.
    """
    logger.info("Starting cache warm-up")
    
    cache = MultiLevelCache()
    
    # Warm agent configs
    async with AsyncSession() as session:
        agents = await session.execute(select(AgentConfig))
        for agent in agents.scalars():
            await cache.set(f"agent:{agent.name}", agent.to_dict(), ttl=86400)
    
    # Warm RAG knowledge
    qdrant = get_qdrant_client()
    knowledge_items = await qdrant.scroll("restaurant_knowledge", limit=100)
    for item in knowledge_items:
        await cache.set(f"knowledge:{item.id}", item, ttl=86400)
    
    # Warm analytics aggregates
    clickhouse = get_clickhouse_client()
    summary = await clickhouse.fetchrow("""
        SELECT
            COUNT(*) as total_conversations,
            AVG(duration) as avg_duration,
            SUM(CASE WHEN success THEN 1 ELSE 0 END) / COUNT(*) as success_rate
        FROM analytics_basic
        WHERE timestamp >= now() - INTERVAL 24 HOUR
    """)
    await cache.set("analytics:24h", dict(summary), ttl=3600)
    
    logger.info("Cache warm-up completed")

# Run on startup
asyncio.create_task(warm_cache())

# Run daily
cron_jobs = [
    cron(warm_cache, hour=5, minute=0)
]
```

---

##### 8.2.3 Cache Metrics & Monitoring (1 day)

Track cache effectiveness:

```python
# Prometheus metrics
cache_hits_total = Counter("cache_hits_total", "Cache hits", ["level"])
cache_misses_total = Counter("cache_misses_total", "Cache misses")
cache_hit_rate = Gauge("cache_hit_rate", "Cache hit rate", ["level"])

# In MultiLevelCache
async def get(self, key: str):
    if key in self.l1_cache:
        cache_hits_total.labels(level="l1").inc()
        return self.l1_cache[key]
    
    redis_value = await self.redis.get(f"cache:{key}")
    if redis_value:
        cache_hits_total.labels(level="l2").inc()
        ...
    
    cache_misses_total.inc()
    return None
```

---

## PHASE 9: Messaging Channels Integration (4 weeks)

**🎯 FINAL PHASE - Canales de Mensajería**

**Objetivo**: Integrar todos los canales de mensajería una vez el core esté completo.

### Sprint 9.1: WhatsApp Business API (Week 19)

#### Tasks

##### 9.1.1 WhatsApp Client Implementation (3 days)

**File**: Create `app/pc/infrastructure/external/whatsapp.py`

```python
import aiohttp
from typing import Optional

class WhatsAppClient:
    """
    Client for WhatsApp Business API (Meta/Cloud API).
    """
    
    def __init__(self):
        self.api_url = "https://graph.facebook.com/v18.0"
        self.phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
        self.token = os.getenv("WHATSAPP_ACCESS_TOKEN")
    
    async def send_text(self, to: str, message: str) -> dict:
        """
        Sends text message via WhatsApp.
        """
        url = f"{self.api_url}/{self.phone_number_id}/messages"
        
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": message}
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {self.token}"}
            ) as response:
                result = await response.json()
                
                if response.status != 200:
                    logger.error(f"WhatsApp send failed: {result}")
                    raise Exception(f"WhatsApp API error: {result}")
                
                logger.info(f"WhatsApp message sent to {to}: {result['messages'][0]['id']}")
                return result
    
    async def send_audio(self, to: str, audio_url: str) -> dict:
        """
        Sends audio message via WhatsApp.
        """
        url = f"{self.api_url}/{self.phone_number_id}/messages"
        
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "audio",
            "audio": {"link": audio_url}
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {self.token}"}
            ) as response:
                result = await response.json()
                return result
    
    async def send_template(self, to: str, template_name: str, components: list) -> dict:
        """
        Sends template message (for opt-ins, notifications).
        """
        url = f"{self.api_url}/{self.phone_number_id}/messages"
        
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": "en"},
                "components": components
            }
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {self.token}"}
            ) as response:
                result = await response.json()
                return result
```

---

##### 9.1.2 WhatsApp Webhook Handler (2 days)

**File**: Create `app/pc/api/v1/webhooks/whatsapp.py`

```python
from fastapi import APIRouter, Request, Header, HTTPException
from app.pc.infrastructure.security.webhook_validator import WebhookValidator

router = APIRouter(prefix="/webhooks/whatsapp", tags=["Webhooks"])

@router.get("/")
async def webhook_verification(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
    hub_verify_token: str = Query(None, alias="hub.verify_token")
):
    """
    WhatsApp webhook verification endpoint.
    Meta calls this to verify webhook URL.
    """
    verify_token = os.getenv("WHATSAPP_VERIFY_TOKEN")
    
    if hub_mode == "subscribe" and hub_verify_token == verify_token:
        logger.info("WhatsApp webhook verified")
        return int(hub_challenge)
    else:
        raise HTTPException(status_code=403, detail="Verification failed")

@router.post("/")
async def webhook_incoming(
    request: Request,
    x_hub_signature_256: str = Header(None)
):
    """
    Receives incoming WhatsApp messages.
    """
    # Validate signature
    validator = WebhookValidator()
    await validator.validate_signature(request, "whatsapp", x_hub_signature_256)
    
    # Parse payload
    payload = await request.json()
    
    logger.info(f"WhatsApp webhook received: {payload}")
    
    # Extract message
    try:
        entry = payload["entry"][0]
        changes = entry["changes"][0]
        value = changes["value"]
        
        if "messages" in value:
            for message in value["messages"]:
                await process_whatsapp_message(message, value["metadata"])
        
        # Mark as read
        # ... (optional)
        
        return {"status": "ok"}
    
    except Exception as e:
        logger.error(f"WhatsApp webhook processing error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def process_whatsapp_message(message: dict, metadata: dict):
    """
    Processes incoming WhatsApp message.
    """
    sender = message["from"]
    message_id = message["id"]
    message_type = message["type"]
    
    # Extract text
    if message_type == "text":
        text = message["text"]["body"]
    elif message_type == "audio":
        # Download and transcribe audio
        audio_id = message["audio"]["id"]
        text = await transcribe_whatsapp_audio(audio_id)
    else:
        logger.warning(f"Unsupported message type: {message_type}")
        return
    
    # Enqueue for processing
    redis = get_redis_client()
    await redis.enqueue_job(
        "process_message",
        payload={
            "sender_id": sender,
            "message_id": message_id,
            "message": text,
            "channel_type": "whatsapp",
            "metadata": {
                "phone_number": metadata["display_phone_number"],
                "raw_message": message
            }
        },
        _queue_name="critical_queue"
    )
    
    logger.info(f"WhatsApp message queued: {message_id}")
```

---

### Sprint 9.2: Telegram & Instagram (Week 20)

#### Tasks

##### 9.2.1 Telegram Bot (2 days)

**File**: Create `app/pc/infrastructure/external/telegram.py`

```python
from telegram import Update, Bot
from telegram.ext import Application, MessageHandler, filters

class TelegramClient:
    """
    Telegram Bot API client.
    """
    
    def __init__(self):
        self.token = os.getenv("TELEGRAM_BOT_TOKEN")
        self.bot = Bot(token=self.token)
        self.app = Application.builder().token(self.token).build()
        
        # Register handlers
        self.app.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message)
        )
    
    async def handle_message(self, update: Update, context):
        """
        Handles incoming Telegram message.
        """
        sender_id = str(update.effective_user.id)
        message_text = update.message.text
        message_id = str(update.message.message_id)
        
        logger.info(f"Telegram message from {sender_id}: {message_text}")
        
        # Enqueue for processing
        redis = get_redis_client()
        await redis.enqueue_job(
            "process_message",
            payload={
                "sender_id": sender_id,
                "message_id": message_id,
                "message": message_text,
                "channel_type": "telegram",
                "metadata": {
                    "username": update.effective_user.username,
                    "first_name": update.effective_user.first_name
                }
            },
            _queue_name="critical_queue"
        )
        
        # Send typing indicator
        await update.message.chat.send_action("typing")
    
    async def send_message(self, chat_id: str, text: str):
        """
        Sends message to Telegram user.
        """
        await self.bot.send_message(chat_id=chat_id, text=text)
    
    def start(self):
        """
        Starts Telegram bot.
        """
        logger.info("Starting Telegram bot")
        self.app.run_polling()
```

**Run as separate service**:
```python
# In docker-compose.yml
telegram-bot:
  build: .
  command: python -m app.pc.infrastructure.external.telegram
  environment:
    - TELEGRAM_BOT_TOKEN=${TELEGRAM_BOT_TOKEN}
```

---

##### 9.2.2 Instagram Messaging (3 days)

**File**: Create `app/pc/infrastructure/external/instagram.py`

```python
class InstagramClient:
    """
    Instagram Messaging API client (via Facebook Graph API).
    """
    
    def __init__(self):
        self.api_url = "https://graph.facebook.com/v18.0"
        self.page_id = os.getenv("INSTAGRAM_PAGE_ID")
        self.token = os.getenv("INSTAGRAM_ACCESS_TOKEN")
    
    async def send_message(self, recipient_id: str, message: str) -> dict:
        """
        Sends Instagram Direct message.
        """
        url = f"{self.api_url}/{self.page_id}/messages"
        
        payload = {
            "recipient": {"id": recipient_id},
            "message": {"text": message}
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {self.token}"}
            ) as response:
                result = await response.json()
                
                if response.status != 200:
                    logger.error(f"Instagram send failed: {result}")
                    raise Exception(f"Instagram API error: {result}")
                
                logger.info(f"Instagram message sent to {recipient_id}")
                return result

# Webhook handler similar to WhatsApp
@router.post("/webhooks/instagram")
async def instagram_webhook(request: Request):
    """Handles incoming Instagram messages."""
    payload = await request.json()
    
    # Process similar to WhatsApp
    ...
```

---

### Sprint 9.3: Twilio (SMS/Voice) (Week 21)

#### Tasks

##### 9.3.1 SMS via Twilio (2 days)

**File**: Create `app/pc/infrastructure/external/twilio_client.py`

```python
from twilio.rest import Client

class TwilioClient:
    """
    Twilio client for SMS and Voice.
    """
    
    def __init__(self):
        self.account_sid = os.getenv("TWILIO_ACCOUNT_SID")
        self.auth_token = os.getenv("TWILIO_AUTH_TOKEN")
        self.phone_number = os.getenv("TWILIO_PHONE_NUMBER")
        self.client = Client(self.account_sid, self.auth_token)
    
    async def send_sms(self, to: str, message: str) -> dict:
        """
        Sends SMS via Twilio.
        """
        message_obj = self.client.messages.create(
            body=message,
            from_=self.phone_number,
            to=to
        )
        
        logger.info(f"SMS sent to {to}: {message_obj.sid}")
        
        return {
            "sid": message_obj.sid,
            "status": message_obj.status,
            "to": to
        }
    
    async def handle_incoming_sms(self, from_number: str, body: str, message_sid: str):
        """
        Handles incoming SMS.
        """
        redis = get_redis_client()
        await redis.enqueue_job(
            "process_message",
            payload={
                "sender_id": from_number,
                "message_id": message_sid,
                "message": body,
                "channel_type": "sms",
                "metadata": {}
            },
            _queue_name="critical_queue"
        )

# Webhook endpoint
@router.post("/webhooks/twilio/sms")
async def twilio_sms_webhook(From: str = Form(...), Body: str = Form(...), MessageSid: str = Form(...)):
    """Twilio SMS webhook."""
    twilio_client = TwilioClient()
    await twilio_client.handle_incoming_sms(From, Body, MessageSid)
    
    return Response(content="", media_type="text/xml")
```

---

##### 9.3.2 Voice Calls (3 days)

**File**: Extend `twilio_client.py` with voice capabilities

```python
class TwilioClient:
    # ... existing code ...
    
    async def handle_incoming_call(self, from_number: str, call_sid: str):
        """
        Handles incoming voice call.
        Uses Twilio's TwiML to interact.
        """
        # Generate TwiML response
        twiml = f"""
        <Response>
            <Gather input="speech" action="/webhooks/twilio/voice/process" method="POST">
                <Say>Welcome to our restaurant. How can I help you today?</Say>
            </Gather>
        </Response>
        """
        
        return twiml
    
    async def process_voice_input(self, speech_result: str, call_sid: str):
        """
        Processes speech input from call.
        """
        # Enqueue message
        redis = get_redis_client()
        await redis.enqueue_job(
            "process_message",
            payload={
                "sender_id": call_sid,
                "message_id": f"call_{call_sid}",
                "message": speech_result,
                "channel_type": "voice",
                "metadata": {"call_sid": call_sid}
            },
            _queue_name="critical_queue"
        )
        
        # Wait for response (with timeout)
        response_text = await self._wait_for_response(call_sid, timeout=10)
        
        # Generate TTS TwiML
        twiml = f"""
        <Response>
            <Say>{response_text}</Say>
            <Gather input="speech" action="/webhooks/twilio/voice/process" method="POST">
                <Say>Is there anything else I can help you with?</Say>
            </Gather>
        </Response>
        """
        
        return twiml

@router.post("/webhooks/twilio/voice")
async def twilio_voice_webhook(CallSid: str = Form(...), From: str = Form(...)):
    """Handles incoming voice call."""
    twilio_client = TwilioClient()
    twiml = await twilio_client.handle_incoming_call(From, CallSid)
    
    return Response(content=twiml, media_type="text/xml")

@router.post("/webhooks/twilio/voice/process")
async def twilio_voice_process(
    SpeechResult: str = Form(...),
    CallSid: str = Form(...)
):
    """Processes speech input from call."""
    twilio_client = TwilioClient()
    twiml = await twilio_client.process_voice_input(SpeechResult, CallSid)
    
    return Response(content=twiml, media_type="text/xml")
```

---

### Sprint 9.4: Unified Outbound Service (Week 22)

#### Tasks

##### 9.4.1 Channel Abstraction Layer (3 days)

**File**: Create `app/pc/infrastructure/channels/channel_manager.py`

```python
from abc import ABC, abstractmethod

class IChannelClient(ABC):
    """
    Abstract interface for all channel clients.
    """
    
    @abstractmethod
    async def send_text(self, recipient: str, message: str) -> dict:
        """Sends text message."""
        pass
    
    @abstractmethod
    async def send_media(self, recipient: str, media_url: str, media_type: str) -> dict:
        """Sends media (image, audio, video)."""
        pass
    
    @abstractmethod
    async def get_channel_type(self) -> str:
        """Returns channel type identifier."""
        pass

class ChannelManager:
    """
    Manages all messaging channels.
    Routes outbound messages to appropriate channel.
    """
    
    def __init__(self):
        self.channels = {
            "whatsapp": WhatsAppClient(),
            "telegram": TelegramClient(),
            "instagram": InstagramClient(),
            "sms": TwilioClient(),
            "voice": TwilioClient(),
            "api": GenericAPIClient()
        }
    
    async def send_message(
        self,
        channel_type: str,
        recipient: str,
        message: str,
        media_url: Optional[str] = None
    ) -> dict:
        """
        Sends message via specified channel.
        """
        client = self.channels.get(channel_type)
        
        if not client:
            raise ValueError(f"Unknown channel type: {channel_type}")
        
        try:
            if media_url:
                result = await client.send_media(recipient, media_url, "audio")
            else:
                result = await client.send_text(recipient, message)
            
            logger.info(f"Message sent via {channel_type} to {recipient}")
            
            # Track metrics
            messages_sent_total.labels(channel=channel_type).inc()
            
            return result
        
        except Exception as e:
            logger.error(f"Failed to send via {channel_type}: {e}")
            messages_failed_total.labels(channel=channel_type).inc()
            raise
```

---

##### 9.4.2 Outbound Worker (2 days)

**File**: Create `app/pc/workers/outbound.py`

```python
from arq import cron
from app.pc.infrastructure.channels.channel_manager import ChannelManager

async def send_outbound_message(ctx, payload: dict):
    """
    Sends outbound message via appropriate channel.
    Worker function for ARQ.
    """
    channel_type = payload["channel_type"]
    recipient = payload["recipient"]
    message = payload["message"]
    media_url = payload.get("media_url")
    
    logger.info(f"Sending outbound message via {channel_type} to {recipient}")
    
    channel_manager = ChannelManager()
    
    try:
        result = await channel_manager.send_message(
            channel_type=channel_type,
            recipient=recipient,
            message=message,
            media_url=media_url
        )
        
        # Update conversation with sent status
        async with AsyncSession() as session:
            await session.execute(
                update(Message)
                .where(Message.id == payload["message_id"])
                .values(
                    sent_at=datetime.utcnow(),
                    status="sent",
                    metadata={"channel_result": result}
                )
            )
            await session.commit()
        
        logger.info(f"Outbound message sent successfully: {result}")
        
        return result
    
    except Exception as e:
        logger.error(f"Outbound message failed: {e}")
        
        # Update with failed status
        async with AsyncSession() as session:
            await session.execute(
                update(Message)
                .where(Message.id == payload["message_id"])
                .values(
                    status="failed",
                    metadata={"error": str(e)}
                )
            )
            await session.commit()
        
        raise  # Re-raise for ARQ retry mechanism

# Register worker
class WorkerSettings:
    functions = [send_outbound_message]
    redis_settings = RedisSettings.from_dsn(REDIS_URL)
```

**Integration in processing worker**:

```python
# In app/pc/workers/processing.py
async def process_message(ctx, payload: dict):
    # ... existing processing ...
    
    # After agent generates response
    response_text = await supervisor.process(message)
    
    # Enqueue outbound message
    await ctx["redis"].enqueue_job(
        "send_outbound_message",
        payload={
            "channel_type": payload["channel_type"],
            "recipient": payload["sender_id"],
            "message": response_text,
            "message_id": generate_id(),
            "media_url": None  # or TTS audio URL if voice channel
        },
        _queue_name="critical_queue"
    )
    
    logger.info(f"Outbound message queued for {payload['sender_id']}")
```

---

## MILESTONES & DELIVERY

### Phase Completion Milestones

```
✅ Phase 1: Analytics & Auto-Improvement - COMPLETADO (Feb 2026)
   - ✅ L1/L2/L3 pipeline funcional con auto-trigger
   - ✅ ClickHouse con 3 tablas + 2 vistas materializadas
   - ✅ Motor de auto-mejora (A/B testing + threshold tuning)
   - ✅ API REST con 4 endpoints
   - ✅ 5 Dashboards Grafana operacionales
   - ✅ 20+ tests automatizados
   - Deliverable: Sistema de analytics en producción
   - Docs: doc/PHASE1_IMPLEMENTATION_SUMMARY.md

⏳ Phase 2: Context Intelligence  
   - Week 5 Demo: All 4 context strategies working
   - Deliverable: Context optimization reducing token costs by 40%

⏳ Phase 3: Data Pipeline & ETL
   - Week 8 Demo: Daily ETL + real-time streaming
   - Deliverable: 30-day data archival pipeline

⏳ Phase 4: Orchestration & Multi-Agent
   - Week 10 Demo: Multi-agent collaboration
   - Deliverable: Agent registry with dynamic loading

⏳ Phase 5: Observability & Monitoring
   - Week 12 Demo: Distributed tracing with Jaeger
   - Deliverable: Complete observability stack

⏳ Phase 6: Security & Compliance
   - Week 14 Demo: GDPR compliance tools
   - Deliverable: Security audit pass

⏳ Phase 7: Testing & Quality Assurance
   - Week 16 Demo: 80%+ test coverage
   - Deliverable: CI/CD pipeline operational

⏳ Phase 8: Performance & Optimization
   - Week 18 Demo: Load test results (1000 req/s)
   - Deliverable: Optimized system with <2s p95 latency

🎯 Phase 9: Messaging Channels (FINAL)
   - Week 22 Demo: All channels integrated
   - Deliverable: Production-ready multi-channel system
```

---

## RISK MANAGEMENT

### High-Risk Items

**Risk 1: LLM API Reliability**
- **Impact**: High - System depends on external APIs
- **Mitigation**: 
  - Dual-provider fallback (OpenAI → Gemini)
  - Circuit breaker pattern
  - Local model backup (optional)

**Risk 2: Data Migration Errors**
- **Impact**: Critical - Could lose data
- **Mitigation**:
  - Verification step in ETL
  - Soft-delete (no hard deletes for 30 days)
  - Daily backups to S3

**Risk 3: Load Testing Failures**
- **Impact**: Medium - May need architectural changes
- **Mitigation**:
  - Early load testing (Sprint 7.2)
  - Incremental scaling tests
  - Queue buffering for spikes

**Risk 4: Channel API Changes**
- **Impact**: Medium - Channels may deprecate APIs
- **Mitigation**:
  - Abstraction layer (IChannelClient)
  - Version pinning
  - Monitoring API changelog

---

## SUCCESS METRICS

### Technical Metrics

- ✅ **Uptime**: 99.9% (excluding planned maintenance)
- ✅ **Response Time**: p95 < 2s, p99 < 5s
- ✅ **Error Rate**: < 1%
- ✅ **Test Coverage**: > 80%
- ✅ **Analytics Success Rate**: > 85%

### Business Metrics

- ✅ **Conversation Success Rate**: > 80%
- ✅ **User Satisfaction**: > 4.0/5.0 (from L2 analysis)
- ✅ **Cost per Conversation**: < $0.10
- ✅ **Channel Availability**: All 6 channels operational

---

## TEAM STRUCTURE

### Recommended Team

- **1 Backend Lead** - Architecture, core engine
- **2 Backend Developers** - Features implementation
- **1 ML Engineer** - Analytics, LLM optimization
- **1 DevOps Engineer** - Infrastructure, monitoring
- **1 QA Engineer** - Testing, quality assurance
- **1 Frontend Developer** (Part-time) - Dashboards

**Total**: 6-7 people full-time

---

## CONCLUSION

Este roadmap prioriza **construir un motor robusto primero**, dejando los canales de mensajería para el final. Esto permite:

1. ✅ **Desarrollo independiente**: No bloqueado por APIs externas
2. ✅ **Testing exhaustivo**: Core validado antes de agregar complejidad
3. ✅ **Arquitectura sólida**: Sistema listo para escalar
4. ✅ **Flexibilidad**: Fácil agregar más canales después

**Duración total**: 20-22 semanas (5 meses)  
**Estrategia**: Core-First, Channels-Last  
**Estado actual**: 85% complete (necesita fases 7-9)

---

**Next Steps**: 

1. Review y ajustes de prioridades
2. Asignar equipo a fases
3. Comenzar Sprint 1.1 (Analytics Auto-Trigger)
