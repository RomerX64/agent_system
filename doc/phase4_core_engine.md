# Fase 4: Core Engine y Abstracción

**Estado**: Completado ✅
**Fecha**: Enero 2026

## Objetivos Alcanzados

Se ha implementado el **"Cerebro"** del sistema, estableciendo una arquitectura multi-agente robusta, escalable y persistente. El sistema ahora tiene la capacidad de enrutar mensajes inteligentemente entre diferentes capacidades (agentes) y mantener el estado de las conversaciones de forma segura en la base de datos central.

## Arquitectura Implementada

### 1. Motor de Orquestación (Layer 6)

Se integró **LangGraph** como motor de ejecución, utilizando un patrón de **Supervisor** para la toma de decisiones.

- **Supervisor Agent**: Un router inteligente (powered by LLM) que evalúa el historial de la conversación y decide qué agente especializado debe actuar paso a paso.
- **StateGraph**: Definición formal del flujo de trabajo (`Supervisor` <-> `Workers`).
- **Dependencies Injection**: El grafo se construye dinámicamente inyectando dependencias (como la conexión a DB), permitiendo un sistema testearle y modular.

```mermaid
graph TD
    User[Mensaje Usuario] --> Processor[MessageProcessor]
    Processor -->|State| Supervisor{Supervisor Router}

    Supervisor -->|Routing| AgentA[Agente A]
    Supervisor -->|Routing| AgentB[Agente B]
    Supervisor -->|FINISH| Response[Respuesta Final]

    AgentA --> Supervisor
    AgentB --> Supervisor

    Response --> Processor
```

### 2. Persistencia Robusta (Layer 7 & Data)

Se reemplazó la memoria en-memoria por defecto de LangGraph por una implementación customizada de **PostgreSQL Checkpointer**.

- **ACID Compliance**: Cada paso del agente ("pensamiento") se guarda transacciónalmente en Postgres.
- **Auditoría Total**: El historial completo y los estados intermedios quedan registrados en la tabla `checkpoints`, permitiendo "Time Travel" y depuración profunda.
- **Integración SQLAlchemy**: Se adaptó el `AsyncPostgresSaver` para reutilizar el pool de conexiones existente de la aplicación (`app.pc.infrastructure.database`).

### 3. Capa de Abstracción (Layer 3)

Se definieron los contratos fundamentales (`Protocols`) que desacoplan el "Core" de las implementaciones futuras ("Plugins" o "Custom").

- **`IAgent`**: Interfaz base para cualquier agente.
- **`ITool`**: Interfaz para herramientas ejecutables.
- **`IMemory`**: Abstracción del sistema de almacenamiento.

### 4. Sistema de Eventos (Layer 4)

Implementación de un sistema de **Redis Pub/Sub** para observabilidad en tiempo real.

- El "pensamiento" del agente puede ser transmitido en vivo al frontend u otros servicios.
- Desacoplamiento total entre la ejecución del agente y los consumidores de sus eventos.

## Componentes Técnicos

| Componente           | Archivo Principal                    | Descripción                                 |
| :------------------- | :----------------------------------- | :------------------------------------------ |
| **Graph Definition** | `core/engine/graph.py`               | Compilación del StateGraph y Configuración. |
| **Router Logic**     | `core/engine/supervisor.py`          | Prompt y lógica del Supervisor.             |
| **Persistence**      | `core/engine/checkpoint/postgres.py` | Adaptador SQLAlchemy para LangGraph.        |
| **Interfaces**       | `core/abstraction/interfaces.py`     | Protocolos Python (`IAgent`, `ITool`...).   |
| **Worker Entry**     | `core/processing/processor.py`       | Puente entre BullMQ y LangGraph.            |

## Siguientes Pasos

Con la Fase 4 cerrada, el sistema está listo para recibir lógica de negocio real. La **Fase 5** se centrará en poblar este ecosistema con agentes analíticos y herramientas concretas.
