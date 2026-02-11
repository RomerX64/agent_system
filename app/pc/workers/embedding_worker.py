"""
Embedding Worker — Arq task for processing document embedding jobs.

Jobs:
    process_embedding_job(ctx, job_id) — parse document, chunk, embed, upsert to Qdrant
"""
import logging
import uuid
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from qdrant_client.models import PointStruct

from app.pc.infrastructure.config import settings
from app.pc.infrastructure.vector import VectorDbService
from app.client.rdb.models import EmbeddingJob
from app.pc.services.documents.document_processor import DocumentProcessor

logger = logging.getLogger(__name__)

_session_factory = None
_vector_service = None
_embeddings = None
_processor = DocumentProcessor(chunk_size=500, chunk_overlap=50)

VECTOR_SIZE = 1536  # text-embedding-3-small


def _get_session_factory():
    global _session_factory
    if _session_factory is None:
        engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
        _session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return _session_factory


def _get_vector_service() -> VectorDbService:
    global _vector_service
    if _vector_service is None:
        _vector_service = VectorDbService(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
    return _vector_service


async def _get_embeddings():
    global _embeddings
    if _embeddings is None:
        from app.pc.services.providers.embedding_provider import get_embeddings_with_fallback
        _embeddings = get_embeddings_with_fallback()
    return _embeddings


async def process_embedding_job(ctx, job_id: int):
    """
    Arq worker task — process a document embedding job.

    1. Load job from DB
    2. Parse document (PDF/Word/Excel/TXT/CSV)
    3. Split into chunks
    4. Generate embeddings
    5. Upsert to Qdrant
    6. Update job status
    """
    logger.info(f"📄 Processing embedding job {job_id}...")

    session_factory = _get_session_factory()
    vector_service = _get_vector_service()
    embeddings = await _get_embeddings()

    async with session_factory() as session:
        # Load job
        stmt = select(EmbeddingJob).where(EmbeddingJob.id == job_id)
        result = await session.execute(stmt)
        job = result.scalars().first()

        if not job:
            logger.error(f"Embedding job {job_id} not found")
            return

        # Mark as processing
        job.status = "processing"
        job.started_at = datetime.utcnow()
        await session.commit()

        try:
            # 1. Parse document into chunks
            chunks = _processor.process(job.file_path, job.file_type)

            if not chunks:
                job.status = "completed"
                job.chunk_count = 0
                job.completed_at = datetime.utcnow()
                await session.commit()
                logger.warning(f"No chunks extracted from job {job_id}")
                return

            # 2. Ensure collection exists
            vector_service.ensure_collection(job.collection_name, VECTOR_SIZE)

            # 3. Generate embeddings and upsert in batches
            BATCH_SIZE = 20
            total_upserted = 0

            for i in range(0, len(chunks), BATCH_SIZE):
                batch = chunks[i:i + BATCH_SIZE]
                texts = [c.content for c in batch]

                # Generate embeddings for batch
                vectors = await embeddings.aembed_documents(texts)

                # Build Qdrant points
                points = []
                for chunk, vector in zip(batch, vectors):
                    point_id = str(uuid.uuid4())
                    points.append(PointStruct(
                        id=point_id,
                        vector=vector,
                        payload={
                            "content": chunk.content,
                            "source": job.file_name,
                            "file_type": job.file_type,
                            "chunk_index": chunk.chunk_index,
                            "total_chunks": len(chunks),
                            "collection": job.collection_name,
                            "job_id": job.id,
                            "metadata": chunk.metadata,
                        },
                    ))

                # Upsert batch
                vector_service.upsert_vectors(job.collection_name, points)
                total_upserted += len(points)

                # Update progress
                job.chunk_count = total_upserted
                await session.commit()

                logger.info(
                    f"  Embedded batch {i // BATCH_SIZE + 1}: "
                    f"{total_upserted}/{len(chunks)} chunks"
                )

            # 4. Mark complete
            job.status = "completed"
            job.chunk_count = total_upserted
            job.completed_at = datetime.utcnow()
            await session.commit()

            logger.info(
                f"✅ Embedding job {job_id} completed: "
                f"{total_upserted} chunks embedded into '{job.collection_name}'"
            )

        except Exception as e:
            job.status = "failed"
            job.error_message = str(e)[:500]
            job.completed_at = datetime.utcnow()
            await session.commit()

            logger.error(f"❌ Embedding job {job_id} failed: {e}")
            raise
