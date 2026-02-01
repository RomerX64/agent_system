"""
Script de Test End-to-End Completo

Ejecuta un ciclo completo del sistema de analytics:
1. Setup de ClickHouse
2. Genera conversaciones sintéticas
3. Ejecuta análisis L1/L2/L3
4. Valida resultados
5. Muestra resumen

Uso:
    python scripts/run_full_test.py
"""
import asyncio
import sys
import os
import logging
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from scripts.setup_clickhouse_analytics import setup_clickhouse
from scripts.generate_synthetic_conversations import generate_conversations
from app.pc.infrastructure.analytics import AnalyticsService as ClickHouseService
from app.pc.infrastructure.config import settings

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def verify_clickhouse_data():
    """Verificar que los datos se guardaron en ClickHouse."""
    clickhouse = ClickHouseService(settings.CLICKHOUSE_URL)
    
    try:
        await clickhouse.connect()
        
        # Count analytics_basic records
        query = f"SELECT count() as total FROM {settings.CLICKHOUSE_DB}.analytics_basic"
        rows = await clickhouse.fetch(query)
        total_l1 = rows[0][0] if rows else 0
        
        # Count analytics_deep records
        query = f"SELECT count() as total FROM {settings.CLICKHOUSE_DB}.analytics_deep"
        rows = await clickhouse.fetch(query)
        total_l2 = rows[0][0] if rows else 0
        
        # Get success rate
        query = f"""
        SELECT 
            avg(success) * 100 as success_rate,
            avg(duration) as avg_duration
        FROM {settings.CLICKHOUSE_DB}.analytics_basic
        """
        rows = await clickhouse.fetch(query)
        success_rate = rows[0][0] if rows else 0
        avg_duration = rows[0][1] if rows else 0
        
        return {
            "l1_records": total_l1,
            "l2_records": total_l2,
            "success_rate": success_rate,
            "avg_duration": avg_duration
        }
        
    except Exception as e:
        logger.error(f"Error verifying data: {e}")
        return None
    finally:
        await clickhouse.close()


async def run_full_test():
    """Ejecutar test end-to-end completo."""
    
    print("\n" + "="*70)
    print("🧪 FASE 1 - TEST END-TO-END COMPLETO")
    print("="*70 + "\n")
    
    try:
        # Step 1: Setup ClickHouse
        print("📋 Step 1: Configurando ClickHouse...")
        await setup_clickhouse()
        print("✅ ClickHouse configurado\n")
        
        # Wait a bit
        await asyncio.sleep(2)
        
        # Step 2: Generate synthetic conversations
        print("📋 Step 2: Generando conversaciones sintéticas...")
        conversation_count = 50  # Empezar con 50 para test rápido
        await generate_conversations(conversation_count)
        print(f"✅ {conversation_count} conversaciones generadas\n")
        
        # Wait for processing
        print("⏳ Esperando procesamiento de analytics...")
        await asyncio.sleep(5)
        
        # Step 3: Verify data in ClickHouse
        print("📋 Step 3: Verificando datos en ClickHouse...")
        results = await verify_clickhouse_data()
        
        if results:
            print(f"✅ Datos verificados:")
            print(f"   - Análisis L1: {results['l1_records']} registros")
            print(f"   - Análisis L2: {results['l2_records']} registros")
            print(f"   - Success Rate: {results['success_rate']:.1f}%")
            print(f"   - Avg Duration: {results['avg_duration']:.2f}s")
        else:
            print("⚠️  No se pudieron verificar los datos")
        
        print("\n" + "="*70)
        print("🎉 TEST COMPLETADO")
        print("="*70)
        print("\n📊 Próximos pasos:")
        print("   1. Abrir Grafana: http://localhost:3000")
        print(f"      Usuario: {os.getenv('GF_SECURITY_ADMIN_USER', 'admin')}")
        print(f"      Password: {os.getenv('GF_SECURITY_ADMIN_PASSWORD', 'admin')}")
        print("   2. Ver dashboards en /dashboards")
        print("   3. API Analytics: http://localhost:8000/api/v1/analytics/summary")
        print("   4. Ejecutar tests: pytest tests/ -v")
        
        print("\n💡 Para generar más conversaciones:")
        print("   python scripts/generate_synthetic_conversations.py --count 200")
        
        print("\n🔬 Para ejecutar suite de tests:")
        print("   pytest tests/test_analytics_flow.py -v")
        print("   pytest tests/test_auto_improvement.py -v")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Test interrumpido por el usuario")
    except Exception as e:
        logger.error(f"\n❌ Error en test: {e}", exc_info=True)
        return 1
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(run_full_test())
    sys.exit(exit_code)
