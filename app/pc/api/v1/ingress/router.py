from fastapi import APIRouter, HTTPException, Depends
from app.pc.api.v1.ingress.schemas import IncomingMessage
from app.pc.services.queue.producer import get_queue_pool
from app.pc.services.security.rate_limiter import get_rate_limit
from arq.connections import ArqRedis
import structlog

logger = structlog.get_logger()

# Router dedicado a Ingesta Genérica
router = APIRouter(prefix="/ingress", tags=["Ingress"])

@router.post("/generic", status_code=202, dependencies=[Depends(get_rate_limit(times=30, seconds=60))])
async def receive_generic_message(
    payload: IncomingMessage,
    queue: ArqRedis = Depends(get_queue_pool)
):
    """
    Endpoint agnóstico para recibir mensajes de cualquier fuente.
    1. Valida el esquema unificado.
    2. Loguea la entrada.
    3. Encola el mensaje para procesamiento asíncrono.
    """

    # 1. Log estructurado (Fundamental para observabilidad)
    await logger.info(
        "ingress.message_received",
        message_id=payload.message_id,
        sender=payload.sender_id,
        channel=payload.channel_type,
        type=payload.content_type
    )

    # 2. Encolar en BullMQ (processing_queue) via Arq
    # We use the generic 'process_message' task name defined in definitions or just the function name
    await queue.enqueue_job("process_message", payload.dict())

    # Por ahora solo retornamos ACK para verificar la API
    return {
        "status": "queued",
        "message_id": payload.message_id,
        "detail": "Message accepted for processing"
    }
