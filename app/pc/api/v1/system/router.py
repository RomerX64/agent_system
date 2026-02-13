import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.config import settings
from app.client.rdb.models import AnalyticsEvent
from app.pc.api.v1.auth.router import get_current_user

router = APIRouter(prefix="/system", tags=["system"], dependencies=[Depends(get_current_user)])
logger = logging.getLogger(__name__)

_db = DatabaseManager(settings.DATABASE_URL)

async def _get_session():
    async with _db.session_factory() as session:
        yield session

class LogEntry(BaseModel):
    id: int
    event_type: str
    user_id: str
    conversation_id: Optional[str]
    data: Dict[str, Any]
    created_at: datetime
    
    class Config:
        from_attributes = True

class LogListResponse(BaseModel):
    items: List[LogEntry]
    limit: int
    
@router.get("/logs", response_model=LogListResponse)
async def get_system_logs(
    limit: int = Query(50, ge=1, le=100),
    event_type: Optional[str] = Query(None),
    conversation_id: Optional[str] = Query(None),
    session: AsyncSession = Depends(_get_session)
):
    """
    Get recent system logs (analytics events) from Postgres.
    For historical logs, we should query ClickHouse (future implementation).
    """
    stmt = select(AnalyticsEvent).order_by(desc(AnalyticsEvent.created_at)).limit(limit)
    
    if event_type:
        stmt = stmt.where(AnalyticsEvent.event_type == event_type)
    if conversation_id:
        stmt = stmt.where(AnalyticsEvent.conversation_id == conversation_id)
        
    result = await session.execute(stmt)
    items = result.scalars().all()
    
    return LogListResponse(
        items=[LogEntry.model_validate(item) for item in items],
        limit=limit
    )
