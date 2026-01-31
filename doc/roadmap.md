# Roadmap de Desarrollo - Plataforma Multi-Cliente

Este roadmap está alineado con la arquitectura de 8 capas, priorizando la construcción de un **Core Engine** robusto y seguro antes de implementar lógica de negocio específica.

## Fase 1: Cimientos de Datos e Infraestructura (Layer 7 & Data)

_Objetivo: Infraestructura de almacenamiento lista para alta demanda._

- [x] **Persistencia y Analítica**:
  - [x] Configurar PostgreSQL (OLTP) y ClickHouse (OLAP).
  - [x] Configurar Redis (Cache/Session) y Qdrant (Vector).
  - [x] Implementar ETL Pipeline básico (Cron job diario Postgres -> ClickHouse).
- [x] **Observabilidad Base**:
  - [x] Configurar Grafana + Prometheus.
  - [x] Implementar Structured Logging (Layer 7).

## Fase 2: Ingesta, Seguridad y Canales (Layers 1 & 8)

_Objetivo: Recibir tráfico de forma segura y unificada._

- [x] **Perímetro de Seguridad (Layer 8)**:
  - [x] Implementar Rate Limiting multinivel (Redis + FastAPI Limiter).
  - [x] Validaciones de Payload (Generic Schema).
- [ ] **Gateways de Entrada (Layer 1)**:
  - [x] Webhook unificado (Generic Ingress API).
  - [ ] Streaming Handler (WebSocket) para llamadas.
  - [x] Integración con Whisper (STT Strategy: Cloud/Local).

## Fase 3: Gestión de Contexto y Colas (Layers 2 & 4)

_Objetivo: Procesamiento asíncrono y memoria inteligente._

- [x] **Motor de Colas (Layer 4)**:
  - [x] Definir prioridades (Critical, Standard, Background).
  - [x] Implementar Workers con estrategias de reintento y DLQ.
- [x] **Context Engineer (Layer 2)**:
  - [x] Token Counter y Memory Loader.
  - [x] Estrategias de compresión (Full, Summary, Window).
  - [x] Motor de Resúmenes (Summarizer Worker).

## Fase 4: Core Engine y Abstracción (Layer 3 & 6)

_Objetivo: El cerebro del sistema, desacoplado del negocio._

- [x] **Capa de Abstracción**:
  - [x] Interfaces: `IAgent`, `IKnowledge`, `IAction`.
  - [x] Plugin Loader (Simplificado a Registry estático por ahora).
- [x] **Orquestador (LangGraph)**:
  - [x] Grafo genérico de estado (Input -> Router -> [Action/RAG] -> Response).
  - [x] Sistema de Eventos (Pub/Sub: `intention.detected`, `response.generated`).

## Fase 5: Motor de Analítica (Layer 5)

_Objetivo: Medición de calidad y auto-mejora._

- [x] **Analytics Workers**:
  - [x] L1: Clasificación rápida.
  - [x] L2: Análisis profundo de calidad (Feedback loop).
  - [x] L3: Detección de patrones (Batch processing).

## Fase 6: Implementación de Referencia (Negocio: Reservas)

_Objetivo: Demostrar las capacidades del sistema con un caso de uso real._

- [x] **Módulo Custom (Example)**:
  - [x] Definición de Flujo: "Reservas de Restaurante".
  - [x] Herramientas: `create_reservation`, `check_availability`.
  - [x] RAG: Menú y políticas cargadas en Qdrant.
  - [x] Validación E2E del flujo completo.

## Fase 7: Expansión de Canales y Producción (Futuro)

_Objetivo: Conectar canales reales y preparar para producción._

- [ ] **Integraición de Canales (Layer 1)**:
  - [ ] WhatsApp Business API (Meta).
  - [ ] Twilio (SMS/Voice).
  - [ ] Telegram Bot API.
- [ ] **Orquestación Avanzada**:
  - [ ] Human-in-the-loop (Escalamiento a agente humano).
  - [ ] Manejo de sesiones complejas (Timeouts, recordatorios).
- [ ] **Hardening**:
  - [ ] Autenticación de Webhooks (HMAC Signature).
  - [ ] Pruebas de Carga (K6/Locust).
