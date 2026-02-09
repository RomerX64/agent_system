"""
Pydantic schemas for the Embeddings API.
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class EmbeddingJobResponse(BaseModel):
    id: int
    file_name: str
    file_type: str
    file_size_bytes: int
    collection_name: str
    status: str
    chunk_count: int
    error_message: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class EmbeddingBatchResponse(BaseModel):
    jobs: List[EmbeddingJobResponse]
    total_files: int
    message: str


class EmbeddingStatusResponse(BaseModel):
    job: EmbeddingJobResponse
    progress: str  # e.g., "queued", "processing (45 chunks)", "completed (120 chunks)"


class CollectionInfo(BaseModel):
    name: str
    vectors_count: int


class CollectionListResponse(BaseModel):
    collections: List[CollectionInfo]
