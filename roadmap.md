# Roadmap de Desarrollo

Este roadmap sigue una estrategia de **desarrollo por capas**, priorizando la robustez de la infraestructura, la ingesta y la orquestación antes de profundizar en la complejidad de los agentes.

## Fase 1: Cimientos de Datos e Infraestructura (Data Layer)

_Objetivo: Tener todos los almacenes de datos listos y conectados._

- [ ] **Infraestructura Docker**:
  - [ ] Configurar ClickHouse y Grafana en `docker-compose.yml`.
  - [ ] Asegurar persistencia de volúmenes (Postgres, Qdrant, Redis, ClickHouse).
- [ ] **Schemas de Base de Datos (PostgreSQL)**:
  - [ ] Tablas Core: `users`, `conversations`, `messages`.
  - [ ] Tablas Negocio: `products`, `orders`, `order_items`.
- [ ] **Gestión de Vectores (Qdrant)**:
  - [ ] Script de inicialización de colecciones (`documents`, `products`).
  - [ ] Pipeline básico de ingestión de documentos (ETL simple).
- [ ] **Configuración ClickHouse**:
  - [ ] Tablas para logs de eventos y métricas de mensajes.

## Fase 2: Capa de Ingesta y Seguridad (Ignite Layer)

_Objetivo: Recibir miles de mensajes sin saturar la base de datos._

- [ ] **API Gateway & Webhook**:
  - [ ] Endpoint `/webhook/whatsapp` (FastAPI).
  - [ ] Validación de firma de WhatsApp (Security).
- [ ] **Burst Protection**:
  - [ ] Implementar Rate Limiter por usuario en Redis.
  - [ ] Implementar **Burst Detector** (Ventana 2s).
- [ ] **Buffering Strategy**:
  - [ ] Lógica de acumulación de mensajes en Redis List.
  - [ ] "Debounce" logic: Agrupar mensajes consecutivos del mismo usuario.

## Fase 3: Orquestación Asíncrona (Queue Layer)

_Objetivo: Procesar mensajes en background de forma ordenada._

- [ ] **Configuración BullMQ**:
  - [ ] Definir colas: `ingress_queue`, `agent_processing_queue`, `outgoing_queue`.
- [ ] **Workers de Infraestructura**:
  - [ ] **Ingress Worker**: Mueve mensajes de Redis Buffer -> Postgres (Batch insert).
  - [ ] **Event Bus**: Emitir evento `message.saved` cuando se consolida un mensaje.

## Fase 4: Motor de Agentes y RAG (Core Engine)

_Objetivo: Lógica de negocio, RAG y generación de órdenes._

- [ ] **LangGraph Setup**:
  - [ ] Grafo de Estado: `input` -> `router` -> `[rag, properties, order, talk]` -> `response`.
- [ ] **RAG Module**:
  - [ ] Retriever de Qdrant para información de productos/servicios.
- [ ] **Order Module**:
  - [ ] Tool para consultar stock/precios.
  - [ ] Tool para crear Orden de Compra (Draft).
- [ ] **Generador de Respuesta**:
  - [ ] Prompt construction con contexto recuperado.

## Fase 5: Salida y Simulación (Output Layer)

_Objetivo: Enviar respuestas y probar el sistema localmente._

- [ ] **Mock de WhatsApp**:
  - [ ] Servicio simple que emula la API de WhatsApp Cloud.
  - [ ] Interfaz/Endpoint para disparar mensajes de prueba "como si fuera un usuario".
- [ ] **Outbound Worker**:
  - [ ] Consumir `outgoing_queue`.
  - [ ] Rate Limiter de salida (evitar ban de Meta).
  - [ ] Conexión al Mock (y switch para API Real).

## Fase 6: Observabilidad y Analítica

_Objetivo: Ver qué está pasando en tiempo real._

- [ ] **Logging Pipeline**:
  - [ ] Decoradores para loguear inputs/outputs de LLM a ClickHouse.
- [ ] **Grafana Dashboards**:
  - [ ] Dashboard de "Ingesta" (Rate, Queue size, Latency).
  - [ ] Dashboard de "Negocio" (Órdenes generadas, Temas RAG).

## Fase 7: Validación de Flujo Completo

- [ ] Pruebas de carga (simular 100 usuarios concurrentes).
- [ ] Verificación de flujo: Usuario pide producto -> RAG busca -> Agente toma pedido -> Genera Orden.
