# Fase 2: Ingesta, Seguridad y Canales

**Estado**: Completado ✅
**Fecha**: Enero 2026

## Objetivos Alcanzados

Se implementó la capa de entrada (Ingress) unificada, desacoplando el sistema Core de los canales específicos (como WhatsApp). Además, se aseguró el perímetro mediante Rate Limiting distribuido y se definió la abstracción para servicios de transcripción de audio (STT).

## Arquitectura Implementada

### Diagrama de Flujo (Ingress)

![Diagrama: phase2_ingress_diagrama_de_flujo_ingress_1](./assets/phase2_ingress_diagrama_de_flujo_ingress_1.png)

### 1. Ingress Layer (Generic API)

Se creó un punto de entrada agnóstico que permite recibir mensajes de cualquier canal mediante transformadores (Adapters):

- **Protocolo Unificado**: `IncomingMessage` (Schema) normaliza texto, audio, ID y sender.
- **Endpoint Genérico**: `POST /api/v1/ingress/generic` recibe estos payloads estandarizados.
- **Beneficio**: Permite probar el sistema sin depender de credenciales reales de Meta/Twilio y facilita cambiar de proveedores a futuro.

### 2. Capa de Seguridad (Layer 8)

- **Rate Limiting**: Implementación usando `fastapi-limiter` sobre Redis.
- **Estrategia**: Token Bucket algorithm. Protege al sistema de abusos y picos de tráfico.
- **Configuración**: Inicializado en el arranque de la aplicación (`startup` event).

### 3. Abstracción de Servicios (Interfaces)

- **STT Strategy**: Interfaz `STTStrategy` para servicios Speech-to-Text.
  - `WhisperCloud`: Adaptador para OpenAI Whisper API (Production).
  - `WhisperLocal`: Adaptador mock/local para desarrollo offline o servidores privados.

### 4. Herramientas de Desarrollo

- **Webhook Simulator**: Script que permite inyectar mensajes al sistema simulando ser un usuario real.
  - Soporta Texto y "Audio" (URLs).
  - No requiere internet ni tokens externos.

## Guía de Uso (Nuevas Herramientas)

### Simular entrada de mensajes

Para probar el flujo de entrada sin conectar un WhatsApp real:

1. Asegúrate que el backend esté corriendo:

   ```bash
   docker compose up -d
   ```

2. Ejecuta el simulador interactivo:

   ```bash
   python scripts/simulate_webhook.py
   ```

3. O envía un mensaje directo:
   ```bash
   python scripts/simulate_webhook.py --text "Hola sistema" --sender "+549111234567"
   ```

## Siguientes Pasos

El sistema está listo para la **Fase 3**, donde los mensajes recibidos serán procesados por Colas (BullMQ) y enriquecidos por el **Context Engineer**.
