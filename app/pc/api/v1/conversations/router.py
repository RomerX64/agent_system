import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy import select, desc, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.config import settings
from app.client.rdb.models import Conversation, Message
from app.pc.api.v1.auth.router import get_current_user
from app.pc.api.v1.conversations.schemas import ConversationListResponse, ConversationResponse, MessageResponse

router = APIRouter(prefix="/conversations", tags=["conversations"], dependencies=[Depends(get_current_user)])
logger = logging.getLogger(__name__)

_db = DatabaseManager(settings.DATABASE_URL)

async def _get_session():
    async with _db.session_factory() as session:
        yield session

@router.get("/", response_model=ConversationListResponse)
async def list_conversations(
    status: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(_get_session)
):
    stmt = select(Conversation)
    count_stmt = select(func.count(Conversation.id))
    
    if status:
        stmt = stmt.where(Conversation.status == status)
        count_stmt = count_stmt.where(Conversation.status == status)
    if user_id:
        stmt = stmt.where(Conversation.user_id == user_id)
        count_stmt = count_stmt.where(Conversation.user_id == user_id)
        
    # Get total count
    total_result = await session.execute(count_stmt)
    total = total_result.scalar() or 0
    
    # Get items
    stmt = stmt.order_by(desc(Conversation.started_at)).offset(offset).limit(limit)
    result = await session.execute(stmt)
    items = result.scalars().all()
    
    return ConversationListResponse(
        items=[ConversationResponse.model_validate(c) for c in items],
        total=total,
        page=(offset // limit) + 1,
        per_page=limit
    )

@router.get("/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: str,
    session: AsyncSession = Depends(_get_session)
):
    stmt = select(Conversation).where(Conversation.id == conversation_id)
    result = await session.execute(stmt)
    conversation = result.scalars().first()
    
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
        
    return ConversationResponse.model_validate(conversation)

@router.get("/{conversation_id}/messages", response_model=list[MessageResponse])
async def get_conversation_messages(
    conversation_id: str,
    session: AsyncSession = Depends(_get_session)
):
    stmt = select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at)
    result = await session.execute(stmt)
    messages = result.scalars().all()
    
    return [MessageResponse.model_validate(m) for m in messages]
