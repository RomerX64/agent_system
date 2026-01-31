from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.pc.infrastructure.database import Base

class Table(Base):
    __tablename__ = "tables"

    id: Mapped[int] = mapped_column(primary_key=True)
    table_number: Mapped[int] = mapped_column(unique=True, index=True)
    capacity: Mapped[int] = mapped_column(Integer)
    location: Mapped[str] = mapped_column(String, nullable=True) # e.g., "Patio", "Main Hall"
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    reservations: Mapped[list["Reservation"]] = relationship(back_populates="table")

class Reservation(Base):
    __tablename__ = "reservations"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_name: Mapped[str] = mapped_column(String, index=True)
    customer_contact: Mapped[str] = mapped_column(String, index=True) # Phone or Email
    reservation_time: Mapped[datetime] = mapped_column(DateTime, index=True)
    guest_count: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String, default="CONFIRMED") # CONFIRMED, CANCELLED, COMPLETED
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    table_id: Mapped[int] = mapped_column(ForeignKey("tables.id"))
    table: Mapped["Table"] = relationship(back_populates="reservations")
