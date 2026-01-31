import requests
import json
import uuid
from datetime import datetime
import argparse

# Configuración por defecto
API_URL = "http://localhost:8000/api/v1/ingress/generic"

def send_message(
    content: str, 
    channel: str = "whatsapp", 
    msg_type: str = "text",
    sender: str = "+123456789"
):
    """Envía un mensaje simulado al endpoint de Ingress."""
    
    payload = {
        "message_id": f"sim_{uuid.uuid4().hex[:8]}",
        "sender_id": sender,
        "channel_type": channel,
        "content_type": msg_type,
        "timestamp": datetime.utcnow().isoformat(),
        "metadata": {"simulator": True}
    }
    
    if msg_type == "text":
        payload["text_body"] = content
    elif msg_type == "audio":
        payload["media_url"] = content # En este caso el content es la URL
        
    print(f"\n[SIMULATOR] Sending to {API_URL}...")
    print(json.dumps(payload, indent=2))
    
    try:
        response = requests.post(API_URL, json=payload)
        print(f"\n[RESPONSE] Status: {response.status_code}")
        print(response.json())
    except requests.exceptions.ConnectionError:
        print(f"\n[ERROR] Cannot connect to {API_URL}. Is the server running?")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Agent System Webhook Simulator")
    parser.add_argument("--text", type=str, help="Text message body")
    parser.add_argument("--audio", type=str, help="Audio URL")
    parser.add_argument("--sender", type=str, default="+54911223344", help="Sender ID")
    
    args = parser.parse_args()
    
    if args.audio:
        send_message(args.audio, msg_type="audio", sender=args.sender)
    elif args.text:
        send_message(args.text, msg_type="text", sender=args.sender)
    else:
        # Interactive mode
        print("--- Interactive Simulator ---")
        while True:
            text = input("\nEnter message (or 'q' to quit): ")
            if text.lower() == 'q':
                break
            send_message(text)
