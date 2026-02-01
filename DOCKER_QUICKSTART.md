# 🐳 Quick Start - Docker Compose

Todo corre en Docker, usando UV para gestión de paquetes Python.

## Setup Inicial

```bash
# 1. Levantar todos los servicios
docker compose up -d --build

# 2. Configurar ClickHouse (dentro del container API)
docker compose exec api python scripts/setup_clickhouse_analytics.py

# 3. Generar conversaciones de prueba
docker compose exec api python scripts/generate_synthetic_conversations.py --count 100

# 4. Ver logs en tiempo real
docker compose logs -f api worker
```

## Accesos

- **API**: http://localhost:8000
- **Grafana**: http://localhost:3000 
  - User: `tomas.romera.developer@gmail.com`
  - Pass: `Admin!123`
- **Prometheus**: http://localhost:9090
- **ClickHouse**: `localhost:8123`

## Comandos Comunes

```bash
# Ver estado de servicios
docker compose ps

# Ver logs
docker compose logs -f <servicio>        # Seguir logs
docker compose logs --tail=50 worker     # Últimas 50 líneas

# Reiniciar servicios
docker compose restart api
docker compose restart worker

# Ejecutar comandos dentro de containers
docker compose exec api bash                  # Shell interactivo
docker compose exec api python <script>       # Ejecutar script
docker compose exec clickhouse clickhouse-client  # Cliente ClickHouse
docker compose exec redis redis-cli          # Cliente Redis

# Detener/Limpiar
docker compose down              # Detener todo
docker compose down -v           # Detener y limpiar volúmenes
docker compose up -d --build     # Rebuild después de cambios
```

## Tests

```bash
# Ejecutar tests (desde container API)
docker compose exec api pytest tests/ -v

# Tests unitarios
docker compose exec api pytest tests/ -v -m unit

# Test específico
docker compose exec api pytest tests/test_analytics_flow.py -v

# Con coverage
docker compose exec api pytest tests/ --cov=app --cov-report=html
```

## Scripts Útiles

```bash
# Test E2E completo
docker compose exec api python scripts/run_full_test.py

# Generar más conversaciones
docker compose exec api python scripts/generate_synthetic_conversations.py --count 200

# Verificar infraestructura
docker compose exec api python scripts/verify_infra.py
```

## Debugging

```bash
# ClickHouse
docker compose exec clickhouse clickhouse-client
> USE agent_system_analytics;
> SHOW TABLES;
> SELECT count() FROM analytics_basic;

# Redis
docker compose exec redis redis-cli
> KEYS *
> MONITOR

# Logs detallados
docker compose logs -f --tail=100 worker

# Entrar al container para debugging
docker compose exec api bash
```

## Troubleshooting

```bash
# Servicios no inician
docker compose ps                    # Ver estado
docker compose logs <servicio>       # Ver errores

# Puerto ocupado
netstat -ano | findstr :8000         # Windows
lsof -i :8000                        # Mac/Linux

# Limpiar todo y empezar de cero
docker compose down -v
docker compose up -d --build

# Rebuild solo un servicio
docker compose build api
docker compose up -d api
```

## UV (Gestor de Paquetes)

UV se usa dentro del Dockerfile. Para agregar dependencias:

```bash
# 1. Agregar a requirements.txt
# 2. Rebuild container
docker compose build api
docker compose up -d api
```

No necesitas ejecutar `uv pip install` manualmente, Docker lo hace automáticamente.

---

Ver [PHASE1_GUIDE.md](PHASE1_GUIDE.md) para documentación completa.
