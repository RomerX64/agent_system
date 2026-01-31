import asyncio
import os
import uuid
from langchain_openai import OpenAIEmbeddings
from qdrant_client.models import PointStruct

from app.pc.infrastructure.database import DatabaseManager, Base
from app.pc.infrastructure.config import settings
from app.pc.infrastructure.vector import VectorDbService
from app.client.rdb.models import Table, Reservation

# Mock Data
TABLES_DATA = [
    {"table_number": 1, "capacity": 2, "location": "Window"},
    {"table_number": 2, "capacity": 2, "location": "Main Hall"},
    {"table_number": 3, "capacity": 4, "location": "Main Hall"},
    {"table_number": 4, "capacity": 4, "location": "Patio"},
    {"table_number": 5, "capacity": 6, "location": "Private Room"},
]

MENU_ITEMS = [
    "Pizza Margherita: Classic tomato and mozzarella pizza.",
    "Vegan Burger: Plant-based patty with avocado and lettuce.",
    "Pasta Carbonara: Creamy pasta with pancetta (contains eggs).",
    "Tiramisu: Coffee-flavoured Italian dessert.",
    "Gluten-Free Brownie: Chocolate dessert suitable for celiacs."
]

async def seed_relational_db():
    print("Seeding Relational DB (Postgres)...")
    db_manager = DatabaseManager(settings.DATABASE_URL)
    
    # Create Tables
    async with db_manager.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with db_manager.session_factory() as session:
        # Check if tables exist
        from sqlalchemy import select
        stmt = select(Table)
        result = await session.execute(stmt)
        existing = result.scalars().all()
        
        if existing:
            print(f"Tables already exist ({len(existing)} found). Skipping.")
        else:
            for t_data in TABLES_DATA:
                t = Table(**t_data)
                session.add(t)
            await session.commit()
            print("Added 5 tables.")
            
    await db_manager.close()

async def seed_vector_db():
    print("Seeding Vector DB (Qdrant)...")
    if not settings.OPENAI_API_KEY:
        print("Skipping RAG Seed: OPENAI_API_KEY not found.")
        return

    vector_service = VectorDbService(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small") # 1536 dim

    collection_name = "restaurant_menu"
    
    try:
        vector_service.ensure_collection(collection_name, vector_size=1536)
        
        points = []
        print("Generating embeddings...")
        vectors = await embeddings.aembed_documents(MENU_ITEMS)
        
        for i, (text, vector) in enumerate(zip(MENU_ITEMS, vectors)):
            point = PointStruct(
                id=str(uuid.uuid4()),
                vector=vector,
                payload={"text": text, "type": "menu_item"}
            )
            points.append(point)
            
        vector_service.upsert_vectors(collection_name, points)
        print(f"Upserted {len(points)} menu items to '{collection_name}'.")

    except Exception as e:
        print(f"Error seeding Qdrant: {e}")

async def main():
    await seed_relational_db()
    await seed_vector_db()
    print("Seeding Complete.")

if __name__ == "__main__":
    asyncio.run(main())
