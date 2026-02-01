"""
Generate Synthetic Conversations for Testing Analytics

Creates 100 synthetic conversations with varied outcomes:
- 70% success, 30% failure
- Mixed sentiments (positive, negative, neutral)
- Realistic conversation flows for restaurant reservations
- Varying durations and message counts

Usage:
    python scripts/generate_synthetic_conversations.py
"""
import asyncio
import json
import random
import logging
from datetime import datetime, timedelta
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core.events import EventManager, EventTypes
from app.pc.infrastructure.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Sample conversation templates
SUCCESS_CONVERSATIONS = [
    {
        "messages": [
            {"role": "user", "content": "Hola, necesito hacer una reserva para 4 personas"},
            {"role": "assistant", "content": "¡Perfecto! ¿Para qué fecha y hora te gustaría la reserva?"},
            {"role": "user", "content": "Para mañana a las 8pm"},
            {"role": "assistant", "content": "Excelente, tu reserva para 4 personas mañana a las 20:00 está confirmada. ¿Alguna preferencia especial?"},
            {"role": "user", "content": "No, está bien así. Gracias!"},
            {"role": "assistant", "content": "¡Perfecto! Te esperamos. ¡Que tengas un buen día!"}
        ],
        "sentiment": "positive",
        "duration_range": (30, 60)
    },
    {
        "messages": [
            {"role": "user", "content": "Buenas tardes, quisiera reservar una mesa"},
            {"role": "assistant", "content": "Con gusto. ¿Cuántas personas y para qué fecha?"},
            {"role": "user", "content": "2 personas para el viernes"},
            {"role": "assistant", "content": "¿Qué hora prefieres?"},
            {"role": "user", "content": "19:30"},
            {"role": "assistant", "content": "Perfecto, reserva confirmada para 2 personas el viernes a las 19:30"}
        ],
        "sentiment": "positive",
        "duration_range": (20, 40)
    },
    {
        "messages": [
            {"role": "user", "content": "Quiero cancelar mi reserva"},
            {"role": "assistant", "content": "Entendido. ¿Me podrías dar tu nombre o número de reserva?"},
            {"role": "user", "content": "Juan Pérez"},
            {"role": "assistant", "content": "Encontré tu reserva para 4 personas el sábado. ¿Confirmas la cancelación?"},
            {"role": "user", "content": "Sí, por favor"},
            {"role": "assistant", "content": "Reserva cancelada exitosamente. ¡Esperamos verte pronto!"}
        ],
        "sentiment": "neutral",
        "duration_range": (15, 30)
    }
]

FAILURE_CONVERSATIONS = [
    {
        "messages": [
            {"role": "user", "content": "hola"},
            {"role": "assistant", "content": "Hola, ¿en qué puedo ayudarte?"},
            {"role": "user", "content": "reserva"},
            {"role": "assistant", "content": "¿Para cuántas personas necesitas la reserva?"},
            {"role": "user", "content": "no se"},
        ],
        "sentiment": "negative",
        "duration_range": (10, 20)
    },
    {
        "messages": [
            {"role": "user", "content": "Necesito una mesa para hoy URGENTE"},
            {"role": "assistant", "content": "Lo siento, pero estamos completamente llenos hoy"},
            {"role": "user", "content": "Esto es inaceptable! Siempre hacen lo mismo"},
            {"role": "assistant", "content": "Entiendo tu frustración. ¿Te gustaría reservar para mañana?"},
            {"role": "user", "content": "No, olvídalo"}
        ],
        "sentiment": "negative",
        "duration_range": (15, 25)
    },
    {
        "messages": [
            {"role": "user", "content": "¿Tienen mesas disponibles?"},
            {"role": "assistant", "content": "Error: No puedo procesar tu solicitud en este momento"}
        ],
        "sentiment": "neutral",
        "duration_range": (5, 10)
    },
    {
        "messages": [
            {"role": "user", "content": "Reserva para 20 personas en 10 minutos"},
            {"role": "assistant", "content": "Lo siento, no es posible hacer una reserva tan grande con tan poca anticipación"},
            {"role": "user", "content": "Pésimo servicio"}
        ],
        "sentiment": "negative",
        "duration_range": (8, 15)
    }
]


async def generate_conversations(count: int = 100):
    """Generate synthetic conversations and emit events."""
    event_manager = EventManager(settings.REDIS_URL)
    
    try:
        logger.info(f"Generating {count} synthetic conversations...")
        
        success_count = int(count * 0.7)  # 70% success
        failure_count = count - success_count
        
        conversations = []
        
        # Generate success conversations
        for i in range(success_count):
            template = random.choice(SUCCESS_CONVERSATIONS)
            conversations.append({
                "template": template,
                "success": True,
                "id": f"synthetic_success_{i}"
            })
        
        # Generate failure conversations
        for i in range(failure_count):
            template = random.choice(FAILURE_CONVERSATIONS)
            conversations.append({
                "template": template,
                "success": False,
                "id": f"synthetic_failure_{i}"
            })
        
        # Shuffle to mix successes and failures
        random.shuffle(conversations)
        
        # Emit events
        for idx, conv in enumerate(conversations):
            template = conv["template"]
            
            # Random duration within template range
            duration = random.uniform(*template["duration_range"])
            
            # Random user_id
            user_id = f"user_{random.randint(1000, 9999)}"
            
            # Build conversation log
            conversation_log = json.dumps({
                "messages": template["messages"],
                "agent": "restaurant_agent",
                "context": {}
            })
            
            # Emit event
            await event_manager.publish(
                channel="analytics",
                event_type=EventTypes.CONVERSATION_ENDED,
                data={
                    "user_id": user_id,
                    "conversation_id": conv["id"],
                    "duration": duration,
                    "conversation_log": conversation_log,
                    "success": conv["success"],
                    "message_id": conv["id"],
                    "message_count": len(template["messages"])
                }
            )
            
            logger.info(f"✅ Generated {idx + 1}/{count}: {conv['id']} (success={conv['success']}, sentiment={template['sentiment']})")
            
            # Small delay to avoid overwhelming the system
            await asyncio.sleep(0.1)
        
        logger.info(f"\n🎉 Successfully generated {count} synthetic conversations!")
        logger.info(f"   Success: {success_count} ({success_count/count*100:.1f}%)")
        logger.info(f"   Failure: {failure_count} ({failure_count/count*100:.1f}%)")
        
    except Exception as e:
        logger.error(f"❌ Failed to generate conversations: {e}")
        raise
    finally:
        await event_manager.close()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Generate synthetic conversations")
    parser.add_argument("--count", type=int, default=100, help="Number of conversations to generate")
    args = parser.parse_args()
    
    asyncio.run(generate_conversations(args.count))
