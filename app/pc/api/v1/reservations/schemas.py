"""
Pydantic schemas for the Reservations REST API.
"""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


# =============================================================================
# REQUEST SCHEMAS
# =============================================================================

class ReservationCreate(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=200)
    customer_contact: str = Field(..., min_length=1, max_length=200)
    reservation_time: datetime
    guest_count: int = Field(..., ge=1)
    duration_minutes: int = Field(default=120, ge=30, le=480)
    notes: Optional[str] = None
    special_requests: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "customer_name": "Juan Pérez",
                "customer_contact": "+54911223344",
                "reservation_time": "2026-02-15T20:00:00",
                "guest_count": 4,
                "duration_minutes": 120,
                "special_requests": "Mesa cerca de la ventana"
            }
        }


class ReservationUpdate(BaseModel):
    customer_name: Optional[str] = None
    customer_contact: Optional[str] = None
    reservation_time: Optional[datetime] = None
    guest_count: Optional[int] = Field(default=None, ge=1)
    duration_minutes: Optional[int] = Field(default=None, ge=30, le=480)
    status: Optional[str] = Field(default=None, pattern="^(CONFIRMED|CANCELLED|COMPLETED)$")
    notes: Optional[str] = None
    special_requests: Optional[str] = None


class AvailabilityQuery(BaseModel):
    date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="YYYY-MM-DD")
    time: str = Field(..., pattern=r"^\d{2}:\d{2}$", description="HH:MM")
    guest_count: int = Field(..., ge=1)
    duration_minutes: int = Field(default=120, ge=30, le=480)


# =============================================================================
# RESPONSE SCHEMAS
# =============================================================================

class TableResponse(BaseModel):
    id: int
    table_number: int
    capacity: int
    location: Optional[str] = None

    class Config:
        from_attributes = True


class ReservationResponse(BaseModel):
    id: int
    customer_name: str
    customer_contact: str
    reservation_time: datetime
    guest_count: int
    duration_minutes: int
    status: str
    notes: Optional[str] = None
    special_requests: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    table: Optional[TableResponse] = None
    synced_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AvailabilityResponse(BaseModel):
    available: bool
    date: str
    time: str
    guest_count: int
    available_tables: List[TableResponse] = []
    message: str


class ReservationListResponse(BaseModel):
    items: List[ReservationResponse]
    total: int
    page: int
    per_page: int
