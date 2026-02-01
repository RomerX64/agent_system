# Fase 1: Analytics & Auto-Improvement - Guía de Ejecución

## 🎯 Resumen

Sistema completo de analytics autónomo con auto-mejora implementado:

- ✅ Pipeline L1 → L2 → L3 automático
- ✅ Emisión y captura de eventos `conversation.ended`
- ✅ Almacenamiento en ClickHouse
- ✅ Motor de auto-mejora (Prompt Optimizer + Threshold Tuner)
- ✅ API REST de analytics
- ✅ 5 Dashboards Grafana
- ✅ Suite de tests con pytest

---

## 🚀 Inicio Rápido

### 1. Instalar Dependencias con UV

```bash
# UV instala dependencias automáticamente
# Si necesitas agregar algo manualmente:
uv pip install <package>

# O agregar a requirements.txt y rebuild
uv pip compile requirements.txt
```

### 2. Levantar Todos los Servicios

```bash
docker compose up -d --build
```

Servicios disponibles:
- **API**: `localhost:8000`
- **PostgreSQL**: `localhost:5432`
- **Redis**: `localhost:6379`
- **ClickHouse**: `localhost:8123`
- **Qdrant**: `localhost:6333`
- **Prometheus**: `localhost:9090`
- **Grafana**: `localhost:3000`
- **Worker**: (interno, no expone puerto)

### 3. Configurar ClickHouse

```bash
# Ejecutar dentro del container de API
docker compose exec api python scripts/setup_clickhouse_analytics.py
```

Esto crea las tablas:
- `analytics_basic` (L1)
- `analytics_deep` (L2)
- `analytics_patterns` (L3)

### 4. Generar Datos Sintéticos

```bash
# Generar 100 conversaciones (70% éxito, 30% fallo)
docker compose exec api python scripts/generate_synthetic_conversations.py --count 100
```

### 5. Ver Logs

```bash
# Ver logs de todos los servicios
docker compose logs -f

# Ver logs específicos
docker compose logs -f api
docker compose logs -f worker
docker compose logs -f clickhouse
```

---

## 📊 Acceder a Dashboards

### Grafana

1. Abrir: http://localhost:3000
2. Login:
   - **Usuario**: tomas.romera.developer@gmail.com
   - **Password**: Admin!123

3. Dashboards disponibles:
   - **Operations**: Volumen de mensajes, tasa de éxito, errores
   - **Business**: Conversiones, engagement, usuarios activos
   - **Performance**: Latencias (p50, p95, p99), tiempos de respuesta
   - **Analytics**: L1/L2/L3 métricas, quality scores
   - **Per-Agent**: Métricas por agente individual

### API Analytics

Endpoints disponibles (con servicios corriendo en Docker):

```bash
# Summary de últimas 24h
curl http://localhost:8000/api/v1/analytics/summary?period=24h

# Trends de success rate últimos 7 días
curl http://localhost:8000/api/v1/analytics/trends?metric=success_rate&period=7d

# Métricas de agente específico
curl http://localhost:8000/api/v1/analytics/agent/restaurant_agent/metrics?period=7d

# Health check
curl http://localhost:8000/api/v1/analytics/health
```

**Nota**: La API corre automáticamente en el container, no necesitas iniciarla manualmente.

---

## 🧪 Ejecutar Tests

### Todos los Tests

```bash
# Ejecutar dentro del container de API
docker compose exec api pytest tests/ -v
```

### Tests por Categoría

```bash
# Solo unitarios
docker compose exec api pytest tests/ -v -m unit

# Solo integración
docker compose exec api pytest tests/ -v -m integration

# Solo end-to-end
docker compose exec api pytest tests/ -v -m e2e

# Excluir tests lentos
docker compose exec api pytest tests/ -v -m "not slow"
```

### Tests Específicos

```bash
# Analytics flow
docker compose exec api pytest tests/test_analytics_flow.py -v

# Auto-improvement
docker compose exec api pytest tests/test_auto_improvement.py -v

# Test específico
docker compose exec api pytest tests/test_analytics_flow.py::test_l1_saves_to_clickhouse -v
```

### Coverage

```bash
# Ejecutar con coverage
docker compose exec api pytest tests/ --cov=app --cov-report=html

# Copiar reporte al host para verlo
docker compose cp api:/app/htmlcov ./htmlcov

# Ver reporte
start htmlcov/index.html  # Windows
open htmlcov/index.html  # Mac/Linux
```

---

## 🔬 Test End-to-End Completo

```bash
# Ejecutar desde el container de API
docker compose exec api python scripts/run_full_test.py
```

Este script:
1. Configura ClickHouse
2. Genera 50 conversaciones sintéticas
3. Verifica que los datos se guardaron
4. Muestra resumen de resultados

---

## 🛠️ Componentes Implementados

### 1. Infraestructura Base

- ✅ [.env](.env) - Variables de entorno actualizadas
- ✅ [docker-compose.yml](docker-compose.yml) - Grafana configurado
- ✅ [requirements.txt](requirements.txt) - pytest agregado
- ✅ [scripts/setup_clickhouse_analytics.py](scripts/setup_clickhouse_analytics.py) - Setup de tablas

### 2. Emisión de Eventos

- ✅ [app/pc/workers/processing.py](app/pc/workers/processing.py) - Emite `conversation.ended`
- ✅ [app/pc/workers/main.py](app/pc/workers/main.py) - EventManager global
- ✅ [scripts/generate_synthetic_conversations.py](scripts/generate_synthetic_conversations.py) - Datos sintéticos

### 3. Pipeline Analytics

- ✅ [app/pc/workers/analytics.py](app/pc/workers/analytics.py) - L1/L2/L3 implementado
- ✅ Subscriber a eventos `conversation.ended`
- ✅ Guardado automático en ClickHouse
- ✅ Trigger L2 en fallos (success=false OR sentiment=negative)
- ✅ Cron job L3 diario (03:00 AM)

### 4. Motor de Auto-Mejora

- ✅ [app/pc/services/auto_improvement/prompt_optimizer.py](app/pc/services/auto_improvement/prompt_optimizer.py)
  - Analiza success rate (ventana 7 días)
  - Genera variantes con GPT-4
  - A/B testing 80/20
  - Tracking de métricas

- ✅ [app/pc/services/auto_improvement/threshold_tuner.py](app/pc/services/auto_improvement/threshold_tuner.py)
  - Análisis ROC
  - Ajuste automático de thresholds
  - Solo cambios significativos (>0.05)

### 5. API y Dashboards

- ✅ [app/pc/api/v1/analytics/router.py](app/pc/api/v1/analytics/router.py) - REST API
- ✅ [grafana/dashboards/](grafana/dashboards/) - 5 dashboards JSON
- ✅ [grafana/datasources/](grafana/datasources/) - Configuración Prometheus + ClickHouse

### 6. Suite de Tests

- ✅ [tests/conftest.py](tests/conftest.py) - Fixtures y configuración
- ✅ [tests/test_analytics_flow.py](tests/test_analytics_flow.py) - 10+ tests de analytics
- ✅ [tests/test_auto_improvement.py](tests/test_auto_improvement.py) - 10+ tests de auto-mejora
- ✅ [scripts/run_full_test.py](scripts/run_full_test.py) - Test E2E completo

---

## 📈 Flujo de Datos

```
Usuario → API → Worker procesa mensaje
                    ↓
            Emite: conversation.ended
                    ↓
        ┌───────────────────────┐
        │  Analytics L1         │ <2s
        │  (sentiment, success) │
        └───────────┬───────────┘
                    ↓
            Guarda en ClickHouse
                    │
        ┌───────────┴───────────┐
        │                       │
    success=true           success=false OR
                          sentiment=negative
        │                       │
        ✓                       ↓
                        ┌───────────────────┐
                        │  Analytics L2     │ 10-30s
                        │  (deep analysis)  │
                        └───────────────────┘
                                ↓
                        Guarda en ClickHouse

        Cron diario 03:00 AM
                ↓
        ┌───────────────────────┐
        │  Analytics L3         │ <5min
        │  (pattern detection)  │
        └───────────────────────┘
                ↓
        Guarda en ClickHouse
                ↓
        ┌───────────────────────┐
        │  Auto-Mejora          │
        │  - Prompt Optimizer   │
        │  - Threshold Tuner    │
        └───────────────────────┘
                ↓
        Actualiza configuración
                ↓
        ┌───────────────────────┐
        │  Grafana Dashboards   │
        │  Visualiza métricas   │
        └───────────────────────┘
```

---

## 🎓 Guía de Pytest (para usuarios de Jest)

### Diferencias Clave

| Jest | Pytest |
|------|--------|
| `describe()` | Agrupación por archivo |
| `test()` / `it()` | `def test_*()` |
| `expect().toBe()` | `assert` |
| `beforeEach()` | `@pytest.fixture` |
| `jest.fn()` | `mock.Mock()` |
| `async/await` | `@pytest.mark.asyncio` |

### Ejemplos

```python
# Jest:
test('should add numbers', () => {
  expect(add(1, 2)).toBe(3);
});

# Pytest:
def test_should_add_numbers():
    assert add(1, 2) == 3
```

```python
# Jest async:
test('should fetch data', async () => {
  const data = await fetchData();
  expect(data).toBeTruthy();
});

# Pytest async:
@pytest.mark.asyncio
async def test_should_fetch_data():
    data = await fetch_data()
    assert data is not None
```

### Comandos Útiles

```bash
# Jest: npm test
# Pytest: pytest

# Jest: npm test -- --watch
# Pytest: pytest-watch  (pip install pytest-watch)

# Jest: npm test -- --coverage
# Pytest: pytest --cov

# Jest: npm test -- ComponentName
# Pytest: pytest -k "test_name_pattern"
```

---

## 🐛 Debugging
Servicios

```bash
# Todos los servicios
docker compose logs -f

# Worker específicamente
docker compose logs -f worker

# API
docker compose logs -f api

# ClickHouse
docker compose logs -f clickhouse

# Ver últimas 100 líneas
docker compose logs --tail=100 worker
```

### Verificar ClickHouse

```bash
# Entrar al container
docker compose exec clickhouse clickhouse-client

# Queries útiles:
SHOW DATABASES;
USE agent_system_analytics;
SHOW TABLES;
SELECT count() FROM analytics_basic;
SELECT sentiment, count() FROM analytics_basic GROUP BY sentiment;
```

### Verificar Redis

```bash
# Entrar a Redis
docker compose exec redis redis-cli

# Ver eventos publicados (en tiempo real)
MONITOR

# Ver keys de A/B tests
KEYS ab_test:*

# Ver contenido de una key
GET ab_test:ab_test_restaurant_agent_20260201
```

### Entrar a un Container

```bash
# Entrar al container de API (para debugging)
docker compose exec api bash

# Desde ahí puedes ejecutar:
python scripts/setup_clickhouse_analytics.py
pytest tests/ -v
python -c "from app.pc.infrastructure.config import settings; print(settings.CLICKHOUSE_URL)"A/B tests
KEYS ab_test:*
```

---

## 📝 Próximos Pasos

### Fase 1 Completada ✅

- [x] Pipeline analytics automático
- [x] Motor de auto-mejora
- [x] Dashboards Grafana
- [x] API REST
- [x] Suite de tests

### Mejoras estado de servicios
docker compose ps

# Si ClickHouse no está corriendo
docker compose up -d clickhouse

# Ver logs de ClickHouse
docker compose logs clickhouse
```

### Error: "EventManager not initialized"

```bash
# Verificar que el worker está corriendo
docker compose ps worker

# Reiniciar worker
docker compose restart worker

# Ver logs del worker
docker compose logs -f worker
```

### Tests fallan con "ModuleNotFoundError"

```bash
# Rebuild containers para instalar dependencias
docker compose build api

# Reiniciar servicios
docker compose up -d
```

### Grafana no muestra datos

```bash
# 1. Verificar que servicios están corriendo
docker compose ps

# 2. Generar datos sintéticos
docker compose exec api python scripts/generate_synthetic_conversations.py --count 50

# 3. Verificar datos en ClickHouse
docker compose exec clickhouse clickhouse-client --query "SELECT count() FROM agent_system_analytics.analytics_basic"

# 4. Ver logs del worker
docker compose logs -f worker

# 5. Refresh dashboard en Grafana
```

### Servicios no inician

```bash
# Limpiar volúmenes y reiniciar todo
docker compose down -v
docker compose up -d --build

# Ver qué servicio está fallando
docker compose ps
docker compose logs <servicio_que_falla>
```

### Puerto ya en uso

```bash
# Verificar qué está usando el puerto
netstat -ano | findstr :8000  # Windows
lsof -i :8000  # Mac/Linux

# Cambiar puerto en docker-compose.yml o detener el proceso
```
# Verificar que ClickHouse está corriendo
docker-compose ps clickhouse

# Si no está corriendo
docker-compose up -d clickhouse
```

### Error: "EventManager not initialized"

```bash
# Asegurarse que workers están corriendo
python -m app.pc.workers.main
```

### Tests fallan con "ModuleNotFoundError"

```bash
# Instalar dependencias de testing
pip install pytest pytest-asyncio pytest-mock
```

### Grafana no muestra datos

1. Verificar datasources configurados
2. Ejecutar `generate_synthetic_conversations.py`
3. Esperar ~30 segundos para procesamiento
4. Refresh dashboard

---

## 📚 Recursos

- [Pytest Documentation](https://docs.pytest.org/)
- [ClickHouse Docs](https://clickhouse.com/docs)
- [Grafana Dashboards](https://grafana.com/docs/grafana/latest/dashboards/)
- [FastAPI Testing](https://fastapi.tiangolo.com/tutorial/testing/)

---

**Fase 1 completada** 🎉

¿Preguntas? Revisa logs o ejecuta `run_full_test.py` para diagnóstico completo.
