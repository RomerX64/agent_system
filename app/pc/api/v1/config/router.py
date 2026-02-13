import logging
from typing import List
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.config import settings
from app.client.rdb.models import AgentConfig
from app.pc.api.v1.auth.router import get_current_user
from app.pc.api.v1.config.schemas import AgentConfigResponse, AgentConfigUpdate

router = APIRouter(prefix="/config/agents", tags=["config"], dependencies=[Depends(get_current_user)])
logger = logging.getLogger(__name__)

_db = DatabaseManager(settings.DATABASE_URL)

async def _get_session():
    async with _db.session_factory() as session:
        yield session

@router.get("/", response_model=List[AgentConfigResponse])
async def list_agent_configs(session: AsyncSession = Depends(_get_session)):
    stmt = select(AgentConfig).order_by(AgentConfig.name)
    result = await session.execute(stmt)
    configs = result.scalars().all()
    return [AgentConfigResponse.model_validate(c) for c in configs]

@router.get("/{name}", response_model=AgentConfigResponse)
async def get_agent_config(name: str, session: AsyncSession = Depends(_get_session)):
    stmt = select(AgentConfig).where(AgentConfig.name == name)
    result = await session.execute(stmt)
    config = result.scalars().first()
    if not config:
        raise HTTPException(status_code=404, detail="Agent config not found")
    return AgentConfigResponse.model_validate(config)

@router.patch("/{name}", response_model=AgentConfigResponse)
async def update_agent_config(
    name: str, 
    update_data: AgentConfigUpdate,
    session: AsyncSession = Depends(_get_session)
):
    stmt = select(AgentConfig).where(AgentConfig.name == name)
    result = await session.execute(stmt)
    config = result.scalars().first()
    
    if not config:
        raise HTTPException(status_code=404, detail="Agent config not found")
        
    data = update_data.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(config, key, value)
        
    await session.commit()
    await session.refresh(config)
    
    # In a real system, we might need to notify active workers to reload config
    # For now, agents load config on instantiation or execution
    
    return AgentConfigResponse.model_validate(config)
