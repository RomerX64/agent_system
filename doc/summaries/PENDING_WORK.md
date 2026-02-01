# PENDING WORK

**Last Updated**: February 1, 2026  
**Purpose**: Prioritized technical debt with specific file paths, implementation details, and time estimates.

---

## TABLE OF CONTENTS

1. [Critical Path (Sprint 1)](#critical-path-sprint-1)
2. [Medium Priority (Sprint 2-3)](#medium-priority-sprint-2-3)
3. [Low Priority (Future/Phase 7)](#low-priority-futurephase-7)
4. [Technical Debt Items](#technical-debt-items)
5. [Quick Wins](#quick-wins)

---

## CRITICAL PATH (Sprint 1)

### 🔴 1. Outbound WhatsApp Integration

**Priority**: P0 - CRITICAL  
**Estimate**: 5 days  
**Blocks**: End-to-end message delivery  
**Status**: ❌ Not Started

#### Files to Create

1. **WhatsApp Client**
   - **Path**: `app/pc/infrastructure/external/whatsapp.py`
   - **Dependencies**: `requests` or `httpx`, Meta Business API credentials
   - **Lines**: ~150 LOC
   
   ```python
   # Structure to implement:
   class WhatsAppClient:
       def __init__(self, api_key: str, phone_number_id: str):
           self.api_key = api_key
           self.base_url = "https://graph.facebook.com/v18.0"
           self.phone_number_id = phone_number_id
       
       async def send_text(self, to: str, message: str) -> dict:
           """Send text message via WhatsApp Business API"""
           ...
       
       async def send_audio(self, to: str, audio_url: str) -> dict:
           """Send audio message (TTS output)"""
           ...
       
       async def verify_webhook(self, signature: str, body: str) -> bool:
           """HMAC signature verification"""
           ...
   ```

2. **Outbound Worker**
   - **Path**: `app/pc/workers/outbound.py`
   - **Dependencies**: `whatsapp.py`, ARQ queue
   - **Lines**: ~100 LOC
   
   ```python
   # Structure to implement:
   async def send_outbound_message(ctx, payload: dict):
       """
       Worker to send messages back to users.
       Handles WhatsApp, SMS fallback, email fallback.
       """
       channel = payload.get("channel_type")  # "whatsapp", "sms", "email"
       sender_id = payload.get("sender_id")
       message = payload.get("message")
       
       if channel == "whatsapp":
           whatsapp = WhatsAppClient(...)
           await whatsapp.send_text(sender_id, message)
       elif channel == "sms":
           # Fallback to Twilio
           ...
       # etc.
   ```

3. **Wire to Processing Worker**
   - **Path**: [app/pc/workers/processing.py](../../app/pc/workers/processing.py)
   - **Modification**: Lines 38-39
   
   ```python
   # Current (commented):
   # await send_outbound_message(sender, response)
   
   # Change to:
   await ctx["redis"].enqueue_job(
       "send_outbound_message",
       channel_type=payload.get("channel_type"),
       sender_id=sender,
       message=response,
       _queue_name="critical_queue"  # High priority
   )
   ```

#### Dependencies
- [ ] Meta Business API account + credentials
- [ ] Phone number ID from Meta
- [ ] Webhook URL configured in Meta dashboard
- [ ] Environment variables: `META_API_KEY`, `META_PHONE_NUMBER_ID`

#### Acceptance Criteria
- [ ] Can send text messages via WhatsApp API
- [ ] Can send audio messages (for TTS)
- [ ] Worker handles failures gracefully (retries, fallback)
- [ ] HMAC signature verification working
- [ ] End-to-end test: POST → Worker → WhatsApp → User receives message

---

### 🔴 2. Analytics Auto-Trigger

**Priority**: P0 - CRITICAL  
**Estimate**: 2 days  
**Blocks**: Autonomous analytics pipeline  
**Status**: 🟡 Partial (service exists, not wired)

#### Files to Modify

1. **Wire Analytics Workers to Events**
   - **Path**: [app/pc/workers/analytics.py](../../app/pc/workers/analytics.py)
   - **Current**: Workers exist but not subscribed to events
   - **Add**: ~50 LOC
   
   ```python
   # Add to analytics.py:
   async def on_conversation_ended(ctx, event_data: dict):
       """
       Auto-triggered when conversation ends.
       Performs L1 analysis and enqueues L2 if needed.
       """
       analytics_service = AnalyticsService()
       
       user_id = event_data["user_id"]
       duration = event_data["duration"]
       conversation_log = event_data["log"]
       
       # L1 Analysis
       result = await analytics_service.analyze_l1(user_id, duration, conversation_log)
       
       # Store in ClickHouse
       await store_to_clickhouse("analytics_basic", result)
       
       # Trigger L2 if needed
       if result["success"] is False or result["sentiment"] == "negative":
           await ctx["redis"].enqueue_job(
               "analyze_l2",
               conversation_log=conversation_log,
               _queue_name="background_queue"
           )
   
   # Register subscriber
   from core.events import EventManager
   event_manager = EventManager(ctx["redis"])
   await event_manager.subscribe("conversation.ended", on_conversation_ended)
   ```

2. **Emit Event in Processing Worker**
   - **Path**: [app/pc/workers/processing.py](../../app/pc/workers/processing.py)
   - **Add**: After line 36
   
   ```python
   # Add after agent response:
   from core.events import EventManager
   
   event_manager = EventManager(ctx["redis"])
   await event_manager.emit("conversation.ended", {
       "user_id": sender,
       "duration": time_elapsed,
       "log": conversation_log,
       "success": response is not None
   })
   ```

3. **L3 Daily Cron**
   - **Path**: [app/pc/workers/main.py](../../app/pc/workers/main.py)
   - **Add**: Cron schedule
   
   ```python
   # Add to WorkerSettings:
   cron_jobs = [
       cron(analyze_l3, hour=3, minute=0)  # Daily at 03:00 AM
   ]
   ```

#### Acceptance Criteria
- [ ] L1 analysis auto-triggers on conversation end (< 2s delay)
- [ ] L2 analysis triggers when success rate < 80%
- [ ] L3 runs daily at 3 AM
- [ ] Events logged with structlog
- [ ] Analytics data stored in ClickHouse

---

### 🔴 3. ETL Daily Job

**Priority**: P0 - CRITICAL  
**Estimate**: 3 days  
**Blocks**: Historical data analysis  
**Status**: ❌ Placeholder Only

#### Files to Complete

1. **ETL Worker**
   - **Path**: [core/engine/db_placeholder.py](../../core/engine/db_placeholder.py)
   - **Current**: Minimal placeholder
   - **Implement**: ~200 LOC
   
   ```python
   # Full implementation needed:
   async def etl_daily_job(ctx):
       """
       Migrates hot data (Postgres) to cold storage (ClickHouse).
       Runs daily at 03:00 AM.
       """
       # 1. Query Postgres for data older than 30 days
       async with AsyncSession() as session:
           cutoff_date = datetime.utcnow() - timedelta(days=30)
           
           # Messages
           messages = await session.execute(
               select(Message).where(Message.created_at < cutoff_date)
           )
           
           # Conversations
           conversations = await session.execute(
               select(Conversation).where(Conversation.created_at < cutoff_date)
           )
       
       # 2. Transform to columnar format
       messages_data = transform_to_columnar(messages.scalars().all())
       conversations_data = transform_to_columnar(conversations.scalars().all())
       
       # 3. Insert to ClickHouse in batches
       clickhouse_client = get_clickhouse_client()
       await clickhouse_client.execute(
           "INSERT INTO messages_log VALUES",
           messages_data,
           batch_size=10000
       )
       
       # 4. Verify row counts
       source_count = len(messages.scalars().all())
       target_count = await clickhouse_client.fetchval(
           "SELECT COUNT(*) FROM messages_log WHERE date >= %(cutoff)s",
           {"cutoff": cutoff_date}
       )
       
       if source_count != target_count:
           logger.error(f"ETL row count mismatch: {source_count} != {target_count}")
           raise Exception("ETL verification failed")
       
       # 5. Soft delete from Postgres
       await session.execute(
           update(Message)
           .where(Message.created_at < cutoff_date)
           .values(archived=True)
       )
       await session.commit()
       
       # 6. Archive to S3 (optional)
       # await upload_to_s3(messages_data, f"archive/{datetime.now().date()}.gz")
       
       logger.info(f"ETL completed: {source_count} rows migrated")
   ```

2. **Schedule in Worker Config**
   - **Path**: [app/pc/workers/main.py](../../app/pc/workers/main.py)
   
   ```python
   cron_jobs = [
       cron(etl_daily_job, hour=3, minute=0),  # 03:00 AM daily
   ]
   ```

#### Dependencies
- [ ] ClickHouse tables created (`messages_log`, `conversations_log`)
- [ ] Postgres models have `archived` boolean field
- [ ] S3 bucket configured (optional for archival)

#### Acceptance Criteria
- [ ] Daily job runs at 3 AM without manual trigger
- [ ] Data older than 30 days migrated to ClickHouse
- [ ] Row count verification passes
- [ ] Postgres data soft-deleted after migration
- [ ] Errors logged and alertable

---

## MEDIUM PRIORITY (Sprint 2-3)

### 🟡 4. Progressive/Aggressive Context Strategies

**Priority**: P1 - HIGH  
**Estimate**: 2 days  
**Blocks**: Mid-range context optimization  
**Status**: 🟡 Commented Out

#### Files to Modify

**Path**: [app/pc/services/context/strategies.py](../../app/pc/services/context/strategies.py)

**Current State**: Lines 50-120 have commented-out classes

**Implementation**:

```python
# Uncomment and complete:
class ProgressiveSummaryStrategy(ContextStrategy):
    """
    For conversations between 4-8K tokens.
    Summarizes older messages, keeps last 10 verbatim.
    """
    async def optimize(self, messages: List[dict], token_count: int) -> List[dict]:
        if token_count < 4000 or token_count > 8000:
            return messages  # Not applicable
        
        # Keep last 10 messages
        recent = messages[-10:]
        older = messages[:-10]
        
        # Summarize older messages
        summary_text = await self.summarizer.summarize(older)
        
        return [
            {"role": "system", "content": f"Previous context: {summary_text}"}
        ] + recent

class AggressiveSummaryStrategy(ContextStrategy):
    """
    For conversations between 8-16K tokens.
    Aggressive 70% compression, keeps last 5 verbatim.
    """
    async def optimize(self, messages: List[dict], token_count: int) -> List[dict]:
        if token_count < 8000 or token_count > 16000:
            return messages
        
        recent = messages[-5:]
        older = messages[:-5]
        
        # Aggressive summarization with higher compression
        summary_text = await self.summarizer.summarize(
            older, 
            compression_ratio=0.7
        )
        
        return [
            {"role": "system", "content": f"Executive summary: {summary_text}"}
        ] + recent
```

#### Acceptance Criteria
- [ ] ProgressiveSummary works for 4-8K token conversations
- [ ] AggressiveSummary works for 8-16K token conversations
- [ ] Summarizer worker handles compression_ratio parameter
- [ ] Context optimization tests pass
- [ ] Performance: < 2s for summarization

---

### 🟡 5. Dead Letter Queue Consumer

**Priority**: P1 - HIGH  
**Estimate**: 1 day  
**Blocks**: Failed job monitoring  
**Status**: ❌ Not Started

#### Files to Create

**Path**: `app/pc/workers/dlq_handler.py`

```python
async def process_failed_job(ctx, job_data: dict):
    """
    Processes jobs that failed 3+ times.
    Manual review and potential retry.
    """
    job_id = job_data["job_id"]
    error = job_data["error"]
    attempts = job_data["attempts"]
    
    logger.critical(
        "Job failed permanently",
        job_id=job_id,
        error=error,
        attempts=attempts
    )
    
    # Store in failed_jobs table for admin review
    async with AsyncSession() as session:
        failed_job = FailedJob(
            job_id=job_id,
            error=str(error),
            attempts=attempts,
            payload=job_data,
            status="pending_review"
        )
        session.add(failed_job)
        await session.commit()
    
    # Optional: Send alert to ops team
    # await send_slack_alert(f"Job {job_id} failed permanently")

# Register as worker
# Add to app/pc/workers/main.py
```

#### Acceptance Criteria
- [ ] Failed jobs stored in database
- [ ] Ops team receives alerts
- [ ] Manual retry mechanism via admin panel
- [ ] Failed jobs don't block queue

---

### 🟡 6. TTS Integration

**Priority**: P2 - MEDIUM  
**Estimate**: 3 days  
**Blocks**: Voice response capability  
**Status**: ❌ Not Started

#### Files to Create

1. **TTS Client**
   - **Path**: `app/pc/infrastructure/external/tts.py`
   
   ```python
   class TTSClient:
       def __init__(self, provider: str = "openai"):
           self.provider = provider
       
       async def synthesize(self, text: str, voice: str = "nova") -> bytes:
           """
           Converts text to speech audio.
           Returns audio bytes (MP3 format).
           """
           if self.provider == "openai":
               # OpenAI TTS API
               response = await openai_client.audio.speech.create(
                   model="tts-1",
                   voice=voice,  # alloy, echo, fable, onyx, nova, shimmer
                   input=text
               )
               return response.content
           
           elif self.provider == "elevenlabs":
               # ElevenLabs API (premium voices)
               ...
           
           elif self.provider == "google":
               # Google Cloud TTS (fallback)
               ...
   ```

2. **Integration in Outbound Worker**
   - **Path**: [app/pc/workers/outbound.py](../../app/pc/workers/outbound.py)
   
   ```python
   # Add voice message handling:
   if payload.get("response_type") == "voice":
       tts = TTSClient(provider="openai")
       audio_bytes = await tts.synthesize(message, voice="nova")
       
       # Upload to CDN or temporary storage
       audio_url = await upload_audio(audio_bytes)
       
       # Send via WhatsApp
       await whatsapp.send_audio(sender_id, audio_url)
   ```

#### Dependencies
- [ ] OpenAI API key with TTS access
- [ ] Audio CDN/storage (S3 or temporary)
- [ ] WhatsApp audio message format support

---

## LOW PRIORITY (Future/Phase 7)

### 🔵 7. WebSocket Streaming

**Priority**: P3 - LOW  
**Estimate**: 5 days  
**Blocks**: Real-time voice calls  
**Status**: ❌ Not Started

**Documented**: [doc/diagramas/detail_channels_security.mermaid](../diagramas/detail_channels_security.mermaid)

#### Files to Create

**Path**: `app/pc/api/v1/websocket/router.py`

```python
from fastapi import WebSocket
from app.pc.services.stt.strategy import WhisperSTT

@router.websocket("/voice")
async def voice_stream(websocket: WebSocket):
    """
    Real-time voice call handling via WebSocket.
    """
    await websocket.accept()
    
    stt = WhisperSTT()
    
    try:
        while True:
            # Receive audio chunk
            audio_chunk = await websocket.receive_bytes()
            
            # Stream to Whisper STT
            text = await stt.transcribe_stream(audio_chunk)
            
            if text:
                # Process message
                response = await process_text_message(text)
                
                # TTS conversion
                tts = TTSClient()
                audio_response = await tts.synthesize(response)
                
                # Send back to user
                await websocket.send_bytes(audio_response)
    
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
```

**Note**: Requires significant infrastructure changes. Deferred to Phase 7.

---

### 🔵 8. HMAC Signature Verification

**Priority**: P2 - MEDIUM (Security)  
**Estimate**: 2 days  
**Blocks**: Webhook security  
**Status**: ❌ Not Started

#### Files to Create

**Path**: `app/pc/services/security/hmac_validator.py`

```python
import hmac
import hashlib

class HMACValidator:
    def __init__(self, secret: str):
        self.secret = secret.encode()
    
    def verify(self, payload: bytes, signature: str) -> bool:
        """
        Verifies HMAC signature for webhook requests.
        """
        expected_sig = hmac.new(
            self.secret,
            payload,
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(signature, expected_sig)

# Integration in ingress router:
@router.post("/generic")
async def receive_generic_message(
    request: Request,
    payload: IncomingMessage
):
    # Get signature from header
    signature = request.headers.get("X-Hub-Signature-256")
    
    # Verify
    validator = HMACValidator(os.getenv("WEBHOOK_SECRET"))
    body = await request.body()
    
    if not validator.verify(body, signature):
        raise HTTPException(status_code=401, detail="Invalid signature")
    
    # Continue processing...
```

---

## TECHNICAL DEBT ITEMS

### Code Quality

1. **Unit Tests** - 0 days invested, 5 days needed
   - [ ] Create `tests/` directory
   - [ ] Write tests for core engine (supervisor, registry)
   - [ ] Write tests for context strategies
   - [ ] Write tests for analytics service
   - [ ] Target: 70% coverage minimum

2. **Type Hints** - 2 days
   - [ ] Add missing type hints to all functions
   - [ ] Run `mypy` for type checking
   - [ ] Fix type inconsistencies

3. **Documentation Strings** - 1 day
   - [ ] Add docstrings to all public methods
   - [ ] Google-style docstrings for consistency

### Performance

4. **Connection Pooling** - 1 day
   - [ ] Optimize Redis connection pool size
   - [ ] Optimize Postgres connection pool
   - [ ] Add connection pool monitoring

5. **Caching Layer** - 2 days
   - [ ] Cache agent registry lookups
   - [ ] Cache LLM responses for common queries (1h TTL)
   - [ ] Cache vector search results

### Observability

6. **Metrics Dashboard** - 2 days
   - [ ] Create Grafana dashboards
   - [ ] Add business metrics (messages/min, success rate)
   - [ ] Add technical metrics (queue depth, worker lag)

7. **Distributed Tracing** - 3 days
   - [ ] Add OpenTelemetry instrumentation
   - [ ] Configure Jaeger/Tempo
   - [ ] Add trace IDs to logs

---

## QUICK WINS

**Can be completed in < 1 hour each**:

1. ✅ **Add Environment Variable Validation**
   - Path: [app/pc/infrastructure/config.py](../../app/pc/infrastructure/config.py)
   - Add pydantic-settings validation for required env vars

2. ✅ **Add Health Check Endpoint**
   - Path: [app/pc/api/v1/health/router.py](../../app/pc/api/v1/health/router.py)
   - Return status of all infrastructure services

3. ✅ **Add Request ID Middleware**
   - Path: [app/pc/main.py](../../app/pc/main.py)
   - Generate UUID for each request, include in logs

4. ✅ **Add Worker Status Dashboard**
   - Create simple HTML page showing ARQ worker status
   - Accessible via `/admin/workers`

5. ✅ **Add Database Migration Tool**
   - Use Alembic for schema migrations
   - Create initial migration for current models

---

## PRIORITY MATRIX

```
┌─────────────────────────────────────────────────────────┐
│                   IMPACT vs EFFORT                       │
│                                                           │
│  High Impact                                              │
│  │                                                        │
│  │  [1] Outbound WhatsApp    [2] Analytics Auto-Trigger  │
│  │                                                        │
│  │  [3] ETL Daily Job                                    │
│  │                                                        │
│  │                           [5] DLQ Consumer            │
│  │                                                        │
│  │  [4] Context Strategies   [6] TTS Integration         │
│  │                                                        │
│  │                           [8] HMAC Validation         │
│  │                                                        │
│  │                           [7] WebSocket Streaming     │
│  │                                                        │
│  Low Impact                                               │
│  └───────────────────────────────────────────────────────│
│     Low Effort           →           High Effort         │
└─────────────────────────────────────────────────────────┘

Start with: [2] → [1] → [3] → [4] → [5]
```

---

## SPRINT PLANNING

### Sprint 1 (Week 1-2): Critical Path
- Day 1-2: Analytics Auto-Trigger (#2)
- Day 3-7: Outbound WhatsApp (#1)
- Day 8-10: ETL Daily Job (#3)

### Sprint 2 (Week 3-4): Medium Priority
- Day 1-2: Context Strategies (#4)
- Day 3: DLQ Consumer (#5)
- Day 4-7: TTS Integration (#6)

### Sprint 3 (Week 5-6): Quality & Security
- Day 1-5: Unit Tests
- Day 6-7: HMAC Validation (#8)
- Day 8-10: Performance optimization (caching, pooling)

---

## RELATED DOCUMENTS

- **Implementation Status**: [IMPLEMENTATION_STATUS.md](./IMPLEMENTATION_STATUS.md)
- **Component Map**: [COMPONENT_MAP.md](./COMPONENT_MAP.md)
- **Integration Guide**: [INTEGRATION_GUIDE.md](./INTEGRATION_GUIDE.md)
- **Architectural Decisions**: [ARCHITECTURAL_DECISIONS.md](./ARCHITECTURAL_DECISIONS.md)

---

**Note**: Time estimates assume 1 developer working full-time. Adjust for your team size and velocity.
