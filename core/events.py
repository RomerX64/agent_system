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
    
    # Operational Events
    ERROR_DETECTED = "system.error"

# Global instance placeholder
# event_manager = EventManager(settings.REDIS_URL)
