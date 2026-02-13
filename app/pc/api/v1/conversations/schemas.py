from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel

# User/Participant schema (simplified)
class Participant(BaseModel):
    id: str
    role: str # user, assistant, etc.

class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    created_at: datetime
    extra_data: dict = {}
    
    class Config:
        from_attributes = True

class ConversationResponse(BaseModel):
    id: str
    user_id: str
    channel: str # whatsapp, etc
    status: str
    started_at: datetime
    ended_at: Optional[datetime]
    last_message_at: Optional[datetime] = None # Calculated field
    message_count: int = 0 # Calculated field
    
    class Config:
        from_attributes = True

class ConversationListResponse(BaseModel):
    items: List[ConversationResponse]
    total: int
    page: int
    per_page: int
