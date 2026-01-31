# Intelligent Agent Backend System

Este proyecto es una **Plataforma Base Multi-Cliente** diseñada para la gestión masiva de mensajería (WhatsApp) mediante Agentes Inteligentes.

No es un simple chatbot; es un sistema de orquestación complejo capaz de manejar miles de mensajes por minuto, gestionando el contexto de forma dinámica y separando estrictamente la infraestructura técnica de la lógica de negocio.

## 🚀 Visión del Proyecto

El objetivo es proveer un **Core Engine** inmutable que resuelva los problemas difíciles de la mensajería a escala (concurrencia, rate limits, manejo de errores, analítica), permitiendo implementar lógica de negocio específica (reservas, ventas, soporte) mediante módulos "plug & play".

### Características Clave

- **Burst Protection**: Sistema de ingesta resiliente que soporta picos de tráfico (10k req/min) usando buffers intermedios.
- **Contexto Dinámico**: Estrategias inteligentes de gestión de memoria (Window, Summary, Aggressive) para optimizar costos y performance de LLM.
- **Arquitectura en Capas**: Separación estricta entre `Platform Core` (Infraestructura) y `Client Logic` (Negocio).
- **RAG Avanzado**: Recuperación de información contextual usando Qdrant.
- **Observabilidad Total**: Traza completa desde el webhook hasta la respuesta del LLM, almacenada en ClickHouse y visualizada en Grafana.

## 🛠️ Tech Stack

- **Lenguaje**: Python 3.11+ (FastAPI)
- **Persistencia**: PostgreSQL (Transaccional) + ClickHouse (Analítica)
- **Cache & Pub/Sub**: Redis
- **Colas**: BullMQ (Gestión masiva de eventos)
- **Vectores**: Qdrant
- **IA**: LangChain + LangGraph (OpenAI / Gemini)
- **Infraestructura**: Docker Compose

## 🏗️ Arquitectura (8 Layers)

El sistema se estructura en 8 capas concéntricas de seguridad y procesamiento:

1.  **Canales (Ingress)**: Webhooks unificados de Texto/Voz y Streaming.
2.  **Context Engineer**: Motor de decisión sobre qué historial enviar al LLM.
3.  **Abstracción**: Interfaces que desacoplan el Core del Cliente.
4.  **Colas (Orquestación)**: Workers especializados (Ingress, Process, Send, Analytics).
5.  **Analítica**: Motores L1 (Rápido), L2 (Calidad), L3 (Patrones).
6.  **Core Engine**: Grafo de agentes (LangGraph) y herramientas.
7.  **Datos (Pipelines)**: Flujos ETL y almacenamiento Hot/Cold.
8.  **Seguridad**: Rate limiters, sanitización y validación de firmas.

## 📂 Estructura del Repositorio

```text
/app
├── pc/                      # PLATFORM CORE (La base del sistema)
│   ├── api/                 # Endpoints y Webhooks
│   ├── services/            # Lógica de Contexto, Auth, Colas
│   ├── workers/             # Procesadores Asíncronos (BullMQ)
│   ├── infrastructure/      # Conexiones DB, Redis, APIs Externas
│   └── interfaces/          # Contratos del sistema
│
└── client/                  # CLIENT LOGIC (Donde vive el negocio)
    ├── graph/               # Definición de Agentes y Flujos
    ├── tools/               # Herramientas (Reservar, Consultar Stock)
    ├── rdb/                 # Modelos SQL propios del cliente
    └── config/              # Configuración específica
```

## 📖 Documentación Adicional

- **[Arquitectura Detallada](./system_architecture.md)**: Diagramas completos de flujos y capas.
- **[Estructura de Backend](./backend_structure.md)**: Explicación profunda de la organización de carpetas.
- **[Roadmap](./roadmap.md)**: Plan de desarrollo faseado.
