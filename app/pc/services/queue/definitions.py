from enum import Enum

class QueueName(str, Enum):
    CRITICAL = "critical_queue"
    STANDARD = "standard_queue"
    BACKGROUND = "background_queue"

class TaskName(str, Enum):
    PROCESS_MESSAGE = "process_message"
    PROCESS_VOICE = "process_voice"
    SEND_MESSAGE = "send_message"
    SUMMARIZE_CONTEXT = "summarize_context"
    ANALYZE_CONVERSATION = "analyze_conversation"

# Default Retry Constants
DEFAULT_MAX_RETRIES = 3
DEFAULT_RETRY_DELAY = 5  # seconds
