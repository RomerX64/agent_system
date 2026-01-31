import logging
from typing import List, Dict, Any
from aiochclient import ChClient
from aiohttp import ClientSession

logger = logging.getLogger(__name__)

class AnalyticsService:
    """
    Service for interacting with ClickHouse for analytics.
    Uses aiochclient for async operations.
    """
    def __init__(self, clickhouse_url: str):
        # clickhouse_url e.g., "http://localhost:8123"
        self.url = clickhouse_url
        self.session: ClientSession | None = None
        self.client: ChClient | None = None

    async def connect(self):
        """Initialize HTTP session and ClickHouse client."""
        if not self.session:
            self.session = ClientSession()
            self.client = ChClient(self.session, url=self.url)

    async def close(self):
        """Close connections."""
        if self.session:
            await self.session.close()
            self.session = None

    async def execute(self, query: str, params: Dict[str, Any] = None):
        """Execute a query without returning result rows (DDL/Insert)."""
        if not self.client:
            await self.connect()
        try:
            await self.client.execute(query, params)
        except Exception as e:
            logger.error(f"ClickHouse execute error: {e}")
            raise

    async def fetch(self, query: str, params: Dict[str, Any] = None) -> List[Dict]:
        """Execute a query and return rows."""
        if not self.client:
            await self.connect()
        try:
            # aiochclient returns list of rows (tuples) or mapped objects depending on usage
            # returning simple rows for now
            return await self.client.fetch(query, params)
        except Exception as e:
            logger.error(f"ClickHouse fetch error: {e}")
            raise

    async def insert(self, table: str, data: List[Dict[str, Any]]):
        """
        Insert a batch of data. 
        Note: aiochclient 'execute' can handle bulk inserts if formatted correctly,
        but typically we construct an INSERT query.
        For simplicity using standard SQL construction or client helpers.
        """
        # A simple implementation assuming columns match keys
        if not data:
            return
        
        # This is a basic implementation. For production, consider using more robust
        # bulk insert methods provided by the library or constructing tailored queries.
        # Here we just pass the query needed.
        if not self.client:
            await self.connect()
            
        try:
            # Requires data to be consistent
            keys = list(data[0].keys())
            # Basic bulk insert is not directly "insert(table, data)" in aiochclient 
            # without SQL construction.
            # We will leave this placeholder to be implemented with specific queries.
            logger.warning("Generic insert not fully implemented, use execute with INSERT query.")
        except Exception as e:
            logger.error(f"ClickHouse insert error: {e}")
