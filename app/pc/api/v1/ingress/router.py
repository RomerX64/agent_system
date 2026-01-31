from fastapi import APIRouter, HTTPException, Depends
from app.pc.api.v1.ingress.schemas import IncomingMessage
# from app.pc.services.queue.producer import QueueProducer # TODO: Implementar producer
import structlog

logger = structlog.get_logger()

# Router dedicado a Ingesta Genérica
router = APIRouter(prefix="/ingress", tags=["Ingress"])

@router.post("/generic", status_code=2020)
async def receive_generic_message(
    payload: IncomingMessage,
    # queue: QueueProducer = Depends(get_queue_producer) # Pending integration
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

    # 2. TODO: Encolar en BullMQ (processing_queue)
    # await queue.publish("process_message", payload.dict())
    
    # Por ahora solo retornamos ACK para verificar la API
    return {
        "status": "queued", 
        "message_id": payload.message_id,
        "detail": "Message accepted for processing"
    }
