"""
Pydantic schemas for the Products REST API.
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


# =============================================================================
# REQUEST SCHEMAS
# =============================================================================

class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1)
    price: float = Field(..., gt=0)
    stock: int = Field(default=0, ge=0)
    category: Optional[str] = Field(None, max_length=100)
    sku: Optional[str] = Field(None, max_length=100)
    image_url: Optional[str] = None
    metadata: dict = Field(default_factory=dict)

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Pizza Margherita",
                "description": "Classic pizza with tomato, mozzarella and basil",
                "price": 12.99,
                "stock": 50,
                "category": "Pizzas",
                "sku": "PIZZA-001"
            }
        }


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    price: Optional[float] = Field(None, gt=0)
    stock: Optional[int] = Field(None, ge=0)
    category: Optional[str] = None
    sku: Optional[str] = None
    image_url: Optional[str] = None
    is_active: Optional[bool] = None
    metadata: Optional[dict] = None


class ProductSearchQuery(BaseModel):
    query: str = Field(..., min_length=1, description="Natural language search query")
    category: Optional[str] = None
    limit: int = Field(default=10, ge=1, le=50)
    min_price: Optional[float] = None
    max_price: Optional[float] = None


# =============================================================================
# RESPONSE SCHEMAS
# =============================================================================

class ProductResponse(BaseModel):
    id: int
    name: str
    description: str
    price: float
    stock: int
    category: Optional[str] = None
    sku: Optional[str] = None
    image_url: Optional[str] = None
    is_active: bool
    metadata: dict = {}
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ProductSearchResult(BaseModel):
    product: ProductResponse
    relevance_score: float


class ProductSearchResponse(BaseModel):
    query: str
    results: List[ProductSearchResult]
    total: int


class ProductListResponse(BaseModel):
    items: List[ProductResponse]
    total: int
    page: int
    per_page: int
