"""
Embeddings REST API Router.
Upload documents (single or batch), check job status, list collections.
"""
import os
import uuid
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from app.pc.services.security.rate_limiter import get_rate_limit
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.config import settings
from app.pc.infrastructure.vector import VectorDbService
from app.pc.services.queue.producer import get_queue_pool
from app.client.rdb.models import EmbeddingJob
from app.pc.api.v1.embeddings.schemas import (
    EmbeddingJobResponse,
    EmbeddingBatchResponse,
    EmbeddingStatusResponse,
    CollectionListResponse,
    CollectionInfo,
)
from arq.connections import ArqRedis
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/embeddings", tags=["Embeddings"])

_db = DatabaseManager(settings.DATABASE_URL)

# Supported file types
SUPPORTED_EXTENSIONS = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".doc": "docx",
    ".xlsx": "xlsx",
    ".xls": "xlsx",
    ".txt": "txt",
    ".csv": "csv",
    ".md": "txt",
    ".json": "txt",
}

UPLOAD_DIR = os.environ.get("UPLOAD_DIR", "data/uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


async def _get_session():
    async with _db.session_factory() as session:
        yield session


def _get_file_type(filename: str) -> str:
    """Get file type from extension."""
    ext = os.path.splitext(filename)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            400,
            f"Unsupported file type: {ext}. Supported: {', '.join(SUPPORTED_EXTENSIONS.keys())}"
        )
    return SUPPORTED_EXTENSIONS[ext]


async def _save_and_enqueue(
    file: UploadFile,
    collection_name: str,
    session: AsyncSession,
    queue: ArqRedis,
) -> EmbeddingJob:
    """Save file to disk, create DB job, enqueue processing."""
    file_type = _get_file_type(file.filename)

    # Save file
    file_id = str(uuid.uuid4())
    safe_name = f"{file_id}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, safe_name)

    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    # Create job in DB
    job = EmbeddingJob(
        file_name=file.filename,
        file_path=file_path,
        file_type=file_type,
        file_size_bytes=len(content),
        collection_name=collection_name,
        status="queued",
    )
    session.add(job)
    await session.flush()  # Get job.id

    # Enqueue processing
    await queue.enqueue_job("process_embedding_job", job.id)
    await logger.info(
        "embedding.job_queued",
        job_id=job.id,
        file_name=file.filename,
        file_type=file_type,
        size_bytes=len(content),
    )

    return job


# =============================================================================
# SINGLE UPLOAD
# =============================================================================

@router.post("/upload", response_model=EmbeddingJobResponse, status_code=202, dependencies=[Depends(get_rate_limit(times=5, seconds=60))])
async def upload_document(
    file: UploadFile = File(...),
    collection_name: str = Form(default="knowledge_base"),
    session: AsyncSession = Depends(_get_session),
    queue: ArqRedis = Depends(get_queue_pool),
):
    """
    Upload a single document for embedding generation.
    The file is saved and processing is enqueued (async).

    Supported formats: PDF, Word (.docx), Excel (.xlsx), TXT, CSV, Markdown, JSON
    """
    job = await _save_and_enqueue(file, collection_name, session, queue)
    await session.commit()
    await session.refresh(job)

    return EmbeddingJobResponse.model_validate(job)


# =============================================================================
# BATCH UPLOAD
# =============================================================================

@router.post("/upload/batch", response_model=EmbeddingBatchResponse, status_code=202, dependencies=[Depends(get_rate_limit(times=2, seconds=60))])
async def upload_documents_batch(
    files: List[UploadFile] = File(...),
    collection_name: str = Form(default="knowledge_base"),
    session: AsyncSession = Depends(_get_session),
    queue: ArqRedis = Depends(get_queue_pool),
):
    """
    Upload multiple documents for embedding generation (batch).
    All files are saved and processing is enqueued individually.
    """
    if not files:
        raise HTTPException(400, "No files provided.")

    jobs = []
    for file in files:
        try:
            job = await _save_and_enqueue(file, collection_name, session, queue)
            jobs.append(job)
        except HTTPException as e:
            # Skip unsupported files but continue with the rest
            await logger.warning("embedding.unsupported_file", file_name=file.filename, error=str(e.detail))

    if not jobs:
        raise HTTPException(400, "No supported files found in the batch.")

    await session.commit()
    for job in jobs:
        await session.refresh(job)

    return EmbeddingBatchResponse(
        jobs=[EmbeddingJobResponse.model_validate(j) for j in jobs],
        total_files=len(jobs),
        message=f"{len(jobs)} file(s) accepted for processing.",
    )


# =============================================================================
# JOB STATUS
# =============================================================================

@router.get("/status/{job_id}", response_model=EmbeddingStatusResponse)
async def get_embedding_status(
    job_id: int,
    session: AsyncSession = Depends(_get_session),
):
    """Get the status of an embedding job."""
    stmt = select(EmbeddingJob).where(EmbeddingJob.id == job_id)
    result = await session.execute(stmt)
    job = result.scalars().first()

    if not job:
        raise HTTPException(404, "Embedding job not found.")

    # Build progress string
    if job.status == "completed":
        progress = f"completed ({job.chunk_count} chunks)"
    elif job.status == "processing":
        progress = f"processing ({job.chunk_count} chunks so far)"
    elif job.status == "failed":
        progress = f"failed: {job.error_message or 'unknown error'}"
    else:
        progress = job.status

    return EmbeddingStatusResponse(
        job=EmbeddingJobResponse.model_validate(job),
        progress=progress,
    )


# =============================================================================
# COLLECTIONS
# =============================================================================

@router.get("/collections", response_model=CollectionListResponse)
async def list_collections():
    """List all Qdrant collections."""
    try:
        vector_service = VectorDbService(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
        collections = vector_service.client.get_collections()

        items = []
        for col in collections.collections:
            try:
                info = vector_service.client.get_collection(col.name)
                items.append(CollectionInfo(
                    name=col.name,
                    vectors_count=info.vectors_count or 0,
                ))
            except Exception:
                items.append(CollectionInfo(name=col.name, vectors_count=0))

        return CollectionListResponse(collections=items)

    except Exception as e:
        raise HTTPException(500, f"Failed to list collections: {str(e)}")
