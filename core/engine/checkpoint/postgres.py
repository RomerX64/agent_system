from typing import Any, AsyncIterator, Dict, Optional, Sequence, Tuple, AsyncGenerator
from contextlib import asynccontextmanager
import logging
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from langgraph.checkpoint.base import (
    BaseCheckpointSaver,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    SerializerProtocol,
)
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

logger = logging.getLogger(__name__)

class PostgresSaver(BaseCheckpointSaver):
    """
    A checkpoint saver that stores checkpoints in a PostgreSQL database using SQLAlchemy.
    """
    
    def __init__(
        self,
        session_factory: Any,
        table_name: str = "checkpoints",
        serde: Optional[SerializerProtocol] = None,
    ) -> None:
        super().__init__(serde=serde or JsonPlusSerializer())
        self.session_factory = session_factory
        self.table_name = table_name

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: Dict[str, Any],
    ) -> RunnableConfig:
        """Save a checkpoint to the database."""
        thread_id = config["configurable"]["thread_id"]
        checkpoint_id = checkpoint["id"]
        parent_checkpoint_id = config["configurable"].get("checkpoint_id")
        
        type_, checkpoint_blob = self.serde.dumps_typed(checkpoint)
        metadata_type, metadata_blob = self.serde.dumps_typed(metadata)
        
        # We assume the table is already created with appropriate columns including bytea/jsonb
        # For simplicity in this adaptation, we cast to appropriate types if needed, 
        # but standard SQLAlchemy text() should handle parameter binding.
        
        query = text(f"""
            INSERT INTO {self.table_name} 
            (thread_id, checkpoint_id, parent_checkpoint_id, checkpoint, metadata)
            VALUES (:thread_id, :checkpoint_id, :parent_checkpoint_id, :checkpoint, :metadata)
            ON CONFLICT (thread_id, checkpoint_id) 
            DO UPDATE SET
                checkpoint = EXCLUDED.checkpoint,
                metadata = EXCLUDED.metadata;
        """)
        
        params = {
            "thread_id": thread_id,
            "checkpoint_id": checkpoint_id,
            "parent_checkpoint_id": parent_checkpoint_id,
            "checkpoint": checkpoint_blob, 
            "metadata": metadata_blob,
        }
        
        async with self.session_factory() as session:
            try:
                await session.execute(query, params)
                await session.commit()
            except Exception as e:
                logger.error(f"Error saving checkpoint: {e}")
                await session.rollback()
                raise
        
        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_id": checkpoint_id,
            }
        }

    async def aget_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
        """Get a checkpoint tuple from the database."""
        thread_id = config["configurable"]["thread_id"]
        checkpoint_id = config["configurable"].get("checkpoint_id")
        
        if checkpoint_id:
            query = text(f"SELECT checkpoint, metadata, parent_checkpoint_id FROM {self.table_name} WHERE thread_id = :thread_id AND checkpoint_id = :checkpoint_id")
            params = {"thread_id": thread_id, "checkpoint_id": checkpoint_id}
        else:
            query = text(f"SELECT checkpoint, metadata, parent_checkpoint_id FROM {self.table_name} WHERE thread_id = :thread_id ORDER BY checkpoint_id DESC LIMIT 1")
            params = {"thread_id": thread_id}
            
        async with self.session_factory() as session:
            result = await session.execute(query, params)
            row = result.mappings().one_or_none()
        
        if not row:
            return None
            
        checkpoint = self.serde.loads_typed((self.json_type, row["checkpoint"]))
        metadata = self.serde.loads_typed((self.json_type, row["metadata"]))
        parent_checkpoint_id = row["parent_checkpoint_id"]
        
        return CheckpointTuple(
            config, checkpoint, metadata, 
            {
                "configurable": {
                    "thread_id": thread_id,
                    "checkpoint_id": checkpoint["id"],
                }
            },
            parent_checkpoint_id
        )

    async def alist(
        self,
        config: Optional[RunnableConfig],
        *,
        filter: Optional[Dict[str, Any]] = None,
        before: Optional[RunnableConfig] = None,
        limit: Optional[int] = None,
    ) -> AsyncIterator[CheckpointTuple]:
        """List checkpoints from the database."""
        thread_id = config["configurable"]["thread_id"]
        query = text(f"SELECT checkpoint, metadata, parent_checkpoint_id FROM {self.table_name} WHERE thread_id = :thread_id ORDER BY checkpoint_id DESC")
        params = {"thread_id": thread_id}
        
        if limit:
            query = text(f"SELECT checkpoint, metadata, parent_checkpoint_id FROM {self.table_name} WHERE thread_id = :thread_id ORDER BY checkpoint_id DESC LIMIT :limit")
            params["limit"] = limit
            
        async with self.session_factory() as session:
            result = await session.execute(query, params)
            rows = result.mappings().all()
        
        for row in rows:
            checkpoint = self.serde.loads_typed((self.json_type, row["checkpoint"]))
            metadata = self.serde.loads_typed((self.json_type, row["metadata"]))
            yield CheckpointTuple(
                config, checkpoint, metadata,
                {
                    "configurable": {
                        "thread_id": thread_id,
                        "checkpoint_id": checkpoint["id"],
                    }
                },
                row["parent_checkpoint_id"]
            )
            
    # Note: `put` and `get_tuple` (sync versions) are not implemented as we are fully async.
    # LangGraph might expect them if not doing purely async, but `AsyncPostgresSaver` usually suffices.
    # To be safe, we can implement them raising NotImplementedError
    def put(self, config: RunnableConfig, checkpoint: Checkpoint, metadata: CheckpointMetadata, new_versions: Dict[str, Any]) -> RunnableConfig:
        raise NotImplementedError("Use aput for async persistence")

    def get_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
        raise NotImplementedError("Use aget_tuple for async persistence")

    def list(self, config: Optional[RunnableConfig], *, filter: Optional[Dict[str, Any]] = None, before: Optional[RunnableConfig] = None, limit: Optional[int] = None) -> Any:
        raise NotImplementedError("Use alist for async persistence")

    # Property needed for BaseCheckpointSaver
    @property
    def json_type(self):
        return "json"
