"""
Stream Processor Worker - Real-time event streaming to ClickHouse.

This worker consumes Redis events and streams them to ClickHouse with buffering
for efficient batch inserts.

Events consumed:
- conversation.* (started, ended, etc.)
- message.* (processed, sent, etc.)
- error.* (occurred, resolved)

Buffering strategy:
- Time-based: Flush after STREAM_BUFFER_WINDOW_SECONDS (default: 30s)
- Size-based: Flush after STREAM_BUFFER_SIZE records (default: 1000)
- Whichever comes first
"""

import asyncio
import logging
import json
from datetime import datetime
from typing import Dict, Any, List
from collections import defaultdict

import redis.asyncio as redis
from aiochclient import ChClient
from aiohttp import ClientSession

from app.pc.infrastructure.config import settings
from core.events import event_manager

logger = logging.getLogger(__name__)


class EventBuffer:
    """
    Buffer for accumulating events before batch insert to ClickHouse.
    """
    
    def __init__(self, max_size: int, max_time_seconds: float):
        self.max_size = max_size
        self.max_time_seconds = max_time_seconds
        
        # Buffers per event type
        self.buffers: Dict[str, List[Dict]] = defaultdict(list)
        self.last_flush = datetime.now()
        
    def add(self, event_type: str, event_data: Dict[str, Any]):
        """Add an event to the buffer."""
        self.buffers[event_type].append(event_data)
        
    def should_flush(self) -> bool:
        """Check if buffer should be flushed."""
        # Size-based flush
        total_size = sum(len(events) for events in self.buffers.values())
        if total_size >= self.max_size:
            return True
        
        # Time-based flush
        elapsed = (datetime.now() - self.last_flush).total_seconds()
        if elapsed >= self.max_time_seconds:
            return True
        
        return False
    
    def get_and_clear(self) -> Dict[str, List[Dict]]:
        """Get all buffered events and clear the buffer."""
        events = dict(self.buffers)
        self.buffers.clear()
        self.last_flush = datetime.now()
        return events
    
    def total_size(self) -> int:
        """Get total number of buffered events."""
        return sum(len(events) for events in self.buffers.values())


class StreamProcessor:
    """
    Stream processor for real-time event ingestion to ClickHouse.
    """
    
    def __init__(
        self,
        redis_url: str,
        clickhouse_host: str,
        clickhouse_port: int,
        buffer_size: int = 1000,
        buffer_window_seconds: float = 30.0
    ):
        self.redis_url = redis_url
        self.clickhouse_host = clickhouse_host
        self.clickhouse_port = clickhouse_port
        
        # Event buffer
        self.buffer = EventBuffer(
            max_size=buffer_size,
            max_time_seconds=buffer_window_seconds
        )
        
        # Event patterns to subscribe to
        patterns = settings.get("STREAM_EVENT_PATTERNS", "conversation.*,message.*,error.*")
        self.patterns = [p.strip() for p in patterns.split(",")]
        
        self.running = False
        
    async def start(self):
        """Start the stream processor."""
        logger.info("🚀 Starting stream processor")
        logger.info(f"   Patterns: {self.patterns}")
        logger.info(f"   Buffer: {self.buffer.max_size} records or {self.buffer.max_time_seconds}s")
        
        self.running = True
        
        # Start both consumer and flusher tasks
        await asyncio.gather(
            self._consume_events(),
            self._periodic_flush(),
        )
    
    async def stop(self):
        """Stop the stream processor."""
        logger.info("🛑 Stopping stream processor")
        self.running = False
        
        # Flush any remaining buffered events
        await self._flush_buffer()
    
    async def _consume_events(self):
        """Consume events from Redis pub/sub."""
        redis_client = redis.from_url(self.redis_url)
        pubsub = redis_client.pubsub()
        
        try:
            # Subscribe to all patterns
            for pattern in self.patterns:
                await pubsub.psubscribe(pattern)
                logger.info(f"📡 Subscribed to pattern: {pattern}")
            
            # Consume messages
            async for message in pubsub.listen():
                if not self.running:
                    break
                
                if message["type"] == "pmessage":
                    await self._handle_event(message)
                    
                # Check if buffer should be flushed
                if self.buffer.should_flush():
                    await self._flush_buffer()
                    
        except Exception as e:
            logger.error(f"❌ Error consuming events: {e}", exc_info=True)
            
        finally:
            await pubsub.unsubscribe()
            await redis_client.close()
    
    async def _handle_event(self, message: Dict[str, Any]):
        """Handle a single Redis pub/sub message."""
        try:
            channel = message["channel"].decode("utf-8")
            data = json.loads(message["data"].decode("utf-8"))
            
            # Extract event type from channel (e.g., "conversation.ended" -> "conversation")
            event_type = channel.split(".")[0]
            
            # Add to buffer
            self.buffer.add(event_type, {
                "channel": channel,
                "timestamp": datetime.now(),
                "data": data
            })
            
            logger.debug(f"📥 Buffered event: {channel} (total: {self.buffer.total_size()})")
            
        except Exception as e:
            logger.error(f"❌ Error handling event: {e}", exc_info=True)
    
    async def _periodic_flush(self):
        """Periodically flush the buffer based on time."""
        while self.running:
            await asyncio.sleep(self.buffer.max_time_seconds)
            
            if self.buffer.total_size() > 0:
                await self._flush_buffer()
    
    async def _flush_buffer(self):
        """Flush buffered events to ClickHouse."""
        events = self.buffer.get_and_clear()
        
        if not events:
            return
        
        total_events = sum(len(event_list) for event_list in events.values())
        logger.info(f"💾 Flushing {total_events} events to ClickHouse")
        
        try:
            async with ClientSession() as session:
                client = ChClient(
                    session,
                    url=f"http://{self.clickhouse_host}:{self.clickhouse_port}"
                )
                
                # Insert events by type
                for event_type, event_list in events.items():
                    await self._insert_events(client, event_type, event_list)
                    
            logger.info(f"✅ Flushed {total_events} events successfully")
            
        except Exception as e:
            logger.error(f"❌ Error flushing events: {e}", exc_info=True)
            # Events are lost - consider adding dead letter queue
    
    async def _insert_events(
        self,
        client: ChClient,
        event_type: str,
        events: List[Dict[str, Any]]
    ):
        """
        Insert events into ClickHouse.
        
        Args:
            client: ClickHouse client
            event_type: Type of events (conversation, message, error)
            events: List of events to insert
        """
        if event_type == "conversation":
            await self._insert_conversations(client, events)
        elif event_type == "message":
            await self._insert_messages(client, events)
        elif event_type == "error":
            await self._insert_errors(client, events)
        else:
            logger.warning(f"⚠️  Unknown event type: {event_type}")
    
    async def _insert_conversations(self, client: ChClient, events: List[Dict]):
        """Insert conversation events to ClickHouse."""
        # Map to conversations_log schema
        rows = []
        
        for event in events:
            data = event["data"]
            
            # Only insert conversation.ended events (full data available)
            if "ended" not in event["channel"]:
                continue
            
            rows.append((
                data.get("conversation_id", ""),
                data.get("user_id", ""),
                data.get("channel", "unknown"),
                "ended",  # status
                data.get("started_at", event["timestamp"]),
                event["timestamp"],  # ended_at
                json.dumps(data),  # metadata
            ))
        
        if rows:
            await client.execute(
                "INSERT INTO conversations_log VALUES",
                *rows
            )
            logger.debug(f"  Inserted {len(rows)} conversations")
    
    async def _insert_messages(self, client: ChClient, events: List[Dict]):
        """Insert message events to ClickHouse."""
        rows = []
        
        for event in events:
            data = event["data"]
            
            rows.append((
                data.get("message_id", ""),
                data.get("conversation_id", ""),
                data.get("role", "user"),
                data.get("content", ""),
                event["timestamp"],  # created_at
                event["timestamp"],  # updated_at
                json.dumps(data),  # metadata
            ))
        
        if rows:
            await client.execute(
                "INSERT INTO messages_log VALUES",
                *rows
            )
            logger.debug(f"  Inserted {len(rows)} messages")
    
    async def _insert_errors(self, client: ChClient, events: List[Dict]):
        """Insert error events to ClickHouse."""
        rows = []
        
        for event in events:
            data = event["data"]
            
            rows.append((
                data.get("error_id", ""),
                data.get("error_type", "unknown"),
                data.get("conversation_id"),
                data.get("user_id"),
                json.dumps(data),  # payload
                event["timestamp"],  # created_at
            ))
        
        if rows:
            await client.execute(
                "INSERT INTO events_log VALUES",
                *rows
            )
            logger.debug(f"  Inserted {len(rows)} errors")


# Global stream processor instance
_stream_processor = None


async def start_stream_processor(ctx: Dict[str, Any]):
    """
    ARQ worker startup function to initialize stream processor.
    
    This runs once when the worker starts.
    """
    global _stream_processor
    
    logger.info("🎬 Initializing stream processor")
    
    _stream_processor = StreamProcessor(
        redis_url=settings.REDIS_URL,
        clickhouse_host=settings.get("CLICKHOUSE_HOST", "localhost"),
        clickhouse_port=int(settings.get("CLICKHOUSE_PORT", 8123)),
        buffer_size=int(settings.get("STREAM_BUFFER_SIZE", 1000)),
        buffer_window_seconds=float(settings.get("STREAM_BUFFER_WINDOW_SECONDS", 30)),
    )
    
    # Start processor in background
    asyncio.create_task(_stream_processor.start())
    
    logger.info("✅ Stream processor initialized")


async def stop_stream_processor(ctx: Dict[str, Any]):
    """
    ARQ worker shutdown function to stop stream processor.
    
    This runs when the worker is shutting down.
    """
    global _stream_processor
    
    if _stream_processor:
        await _stream_processor.stop()
        logger.info("✅ Stream processor stopped")
