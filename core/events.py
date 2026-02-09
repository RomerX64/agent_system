import json
import logging
import time
from typing import Any, Dict, Optional
from redis.asyncio import Redis

logger = logging.getLogger(__name__)

class EventManager:
    """
    Manages system events using Redis Pub/Sub.
    """

    def __init__(self, redis_url: str):
        self.redis = Redis.from_url(redis_url, decode_responses=True)

    async def publish(self, channel: str, event_type: str, data: Dict[str, Any], metadata: Optional[Dict[str, Any]] = None):
        """
        Publish an event to a specific channel.
        """
        payload = {
            "type": event_type,
            "timestamp": time.time(),
            "data": data,
            "metadata": metadata or {}
        }

        try:
            await self.redis.publish(channel, json.dumps(payload))
            logger.debug(f"Published event {event_type} to {channel}")
        except Exception as e:
            logger.error(f"Failed to publish event {event_type}: {e}")

    async def close(self):
        await self.redis.close()


from enum import Enum

class EventTypes(str, Enum):
    """
    System-wide event types for Pub/Sub.
    """
    # Lifecycle Events
    CONVERSATION_STARTED = "conversation.started"
    CONVERSATION_ENDED = "conversation.ended"

    # Analytics Events
    ANALYTICS_L1_COMPLETED = "analytics.l1.completed"
    ANALYTICS_L2_REQUIRED = "analytics.l2.required"
    ANALYTICS_L2_COMPLETED = "analytics.l2.completed"
    ANALYTICS_PATTERN_DETECTED = "analytics.pattern.detected"

    # Agent SDK Events
    AGENT_INVOKED = "agent.invoked"
    AGENT_COMPLETED = "agent.completed"
    AGENT_ERROR = "agent.error"

    # Operational Events
    ERROR_DETECTED = "system.error"


# =============================================================================
# GLOBAL EVENT MANAGER
# =============================================================================

_event_manager: EventManager = None


def get_event_manager() -> EventManager:
    """Get or create the global EventManager instance."""
    global _event_manager
    if _event_manager is None:
        from app.pc.infrastructure.config import settings
        redis_url = getattr(settings, 'REDIS_URL', 'redis://localhost:6379')
        _event_manager = EventManager(redis_url)
    return _event_manager


# Lazy proxy for backward compatibility
class _EventManagerProxy:
    """Lazy proxy for event_manager that initializes on first use."""

    def __getattr__(self, name):
        return getattr(get_event_manager(), name)


event_manager = _EventManagerProxy()
