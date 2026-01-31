# Roadmap de Desarrollo - Plataforma Multi-Cliente

Este roadmap está alineado con la arquitectura de 8 capas, priorizando la construcción de un **Core Engine** robusto y seguro antes de implementar lógica de negocio específica.

## Fase 1: Cimientos de Datos e Infraestructura (Layer 7 & Data)

_Objetivo: Infraestructura de almacenamiento lista para alta demanda._

- [ ] **Persistencia y Analítica**:
  - [ ] Configurar PostgreSQL (OLTP) y ClickHouse (OLAP).
  - [ ] Configurar Redis (Cache/Session) y Qdrant (Vector).
  - [ ] Implementar ETL Pipeline básico (Cron job diario Postgres -> ClickHouse).
- [ ] **Observabilidad Base**:
  - [ ] Configurar Grafana + Prometheus.
  - [ ] Implementar Structured Logging (Layer 7).

## Fase 2: Ingesta, Seguridad y Canales (Layers 1 & 8)

_Objetivo: Recibir tráfico de forma segura y unificada._

- [ ] **Perímetro de Seguridad (Layer 8)**:
  - [ ] Implementar Rate Limiting multinivel (Redis Token Bucket).
  - [ ] Validaciones de Firma (WhatsApp) y Payload.
- [ ] **Gateways de Entrada (Layer 1)**:
  - [ ] Webhook unificado (Texto/Voz).
  - [ ] Streaming Handler (WebSocket) para llamadas.
  - [ ] Integración con Whisper (STT) para audios.

## Fase 3: Gestión de Contexto y Colas (Layers 2 & 4)

_Objetivo: Procesamiento asíncrono y memoria inteligente._

- [ ] **Motor de Colas (Layer 4)**:
  - [ ] Definir prioridades (Critical, Standard, Background).
  - [ ] Implementar Workers con estrategias de reintento y DLQ.
- [ ] **Context Engineer (Layer 2)**:
  - [ ] Token Counter y Memory Loader.
  - [ ] Estrategias de compresión (Full, Summary, Window).
  - [ ] Motor de Resúmenes (Summarizer Worker).

## Fase 4: Core Engine y Abstracción (Layer 3 & 6)

_Objetivo: El cerebro del sistema, desacoplado del negocio._

- [ ] **Capa de Abstracción**:
  - [ ] Interfaces: `IAgent`, `IKnowledge`, `IAction`.
  - [ ] Plugin Loader para módulos custom.
- [ ] **Orquestador (LangGraph)**:
  - [ ] Grafo genérico de estado (Input -> Router -> [Action/RAG] -> Response).
  - [ ] Sistema de Eventos (Pub/Sub: `intention.detected`, `response.generated`).

## Fase 5: Motor de Analítica (Layer 5)

_Objetivo: Medición de calidad y auto-mejora._

- [ ] **Analytics Workers**:
  - [ ] L1: Clasificación rápida.
  - [ ] L2: Análisis profundo de calidad (Feedback loop).
  - [ ] L3: Detección de patrones (Batch processing).

## Fase 6: Implementación de Referencia (Negocio: Reservas)

_Objetivo: Demostrar las capacidades del sistema con un caso de uso real._

- [ ] **Módulo Custom (Example)**:
  - [ ] Definición de Flujo: "Reservas de Restaurante".
  - [ ] Herramientas: `create_reservation`, `check_availability`.
  - [ ] RAG: Menú y políticas cargadas en Qdrant.
  - [ ] Validación E2E del flujo completo.
