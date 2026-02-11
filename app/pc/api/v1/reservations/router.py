"""
Reservations REST API Router.
Full CRUD + availability checking + calendar sync enqueue.
"""
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query
from app.pc.services.security.rate_limiter import get_rate_limit
from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.config import settings
from app.pc.services.queue.producer import get_queue_pool
from app.client.rdb.models import Reservation, Table
from app.pc.api.v1.reservations.schemas import (
    ReservationCreate,
    ReservationUpdate,
    ReservationResponse,
    ReservationListResponse,
    AvailabilityQuery,
    AvailabilityResponse,
    TableResponse,
)
from arq.connections import ArqRedis
import structlog

logger = structlog.get_logger()

router = APIRouter(prefix="/reservations", tags=["Reservations"], dependencies=[Depends(get_rate_limit(times=20, seconds=60))])

# DB session helper
_db = DatabaseManager(settings.DATABASE_URL)


async def _get_session():
    async with _db.session_factory() as session:
        yield session


# =============================================================================
# AVAILABILITY
# =============================================================================

@router.post("/availability", response_model=AvailabilityResponse)
async def check_availability(
    query: AvailabilityQuery,
    session: AsyncSession = Depends(_get_session),
):
    """Check table availability for a given date/time/party size."""
    try:
        target_time = datetime.strptime(f"{query.date} {query.time}", "%Y-%m-%d %H:%M")
    except ValueError:
        raise HTTPException(400, "Invalid date/time format. Use YYYY-MM-DD and HH:MM.")

    end_time = target_time + timedelta(minutes=query.duration_minutes)

    # Find tables with enough capacity
    stmt = select(Table).where(Table.capacity >= query.guest_count, Table.is_active == True)
    result = await session.execute(stmt)
    suitable_tables = result.scalars().all()

    available = []
    for table in suitable_tables:
        overlap_stmt = select(Reservation).where(
            Reservation.table_id == table.id,
            Reservation.status == "CONFIRMED",
            Reservation.reservation_time < end_time,
            Reservation.reservation_time + timedelta(minutes=query.duration_minutes) > target_time,
        )
        overlap_result = await session.execute(overlap_stmt)
        if not overlap_result.scalars().first():
            available.append(table)

    return AvailabilityResponse(
        available=len(available) > 0,
        date=query.date,
        time=query.time,
        guest_count=query.guest_count,
        available_tables=[TableResponse.model_validate(t) for t in available],
        message=f"{'Yes' if available else 'No'}, {'we have' if available else 'no'} availability for {query.guest_count} guests at {query.time} on {query.date}.",
    )


# =============================================================================
# CREATE
# =============================================================================

@router.post("/", response_model=ReservationResponse, status_code=201)
async def create_reservation(
    data: ReservationCreate,
    session: AsyncSession = Depends(_get_session),
    queue: ArqRedis = Depends(get_queue_pool),
):
    """Create a new reservation and enqueue calendar sync."""
    end_time = data.reservation_time + timedelta(minutes=data.duration_minutes)

    # Find best table (smallest capacity that fits)
    stmt = select(Table).where(
        Table.capacity >= data.guest_count, Table.is_active == True
    ).order_by(Table.capacity.asc())
    result = await session.execute(stmt)
    suitable_tables = result.scalars().all()

    assigned_table = None
    for table in suitable_tables:
        overlap_stmt = select(Reservation).where(
            Reservation.table_id == table.id,
            Reservation.status == "CONFIRMED",
            Reservation.reservation_time < end_time,
            Reservation.reservation_time + timedelta(minutes=data.duration_minutes) > data.reservation_time,
        )
        overlap_result = await session.execute(overlap_stmt)
        if not overlap_result.scalars().first():
            assigned_table = table
            break

    if not assigned_table:
        raise HTTPException(409, "No table available for that time slot.")

    reservation = Reservation(
        customer_name=data.customer_name,
        customer_contact=data.customer_contact,
        reservation_time=data.reservation_time,
        guest_count=data.guest_count,
        duration_minutes=data.duration_minutes,
        notes=data.notes,
        special_requests=data.special_requests,
        table_id=assigned_table.id,
    )
    session.add(reservation)
    await session.commit()
    await session.refresh(reservation, attribute_names=["table"])

    # Enqueue calendar sync
    await queue.enqueue_job("sync_reservation_calendar", reservation.id, "create")
    await logger.info("reservation.created", reservation_id=reservation.id)

    return ReservationResponse.model_validate(reservation)


# =============================================================================
# LIST
# =============================================================================

@router.get("/", response_model=ReservationListResponse)
async def list_reservations(
    status: Optional[str] = Query(None, pattern="^(CONFIRMED|CANCELLED|COMPLETED)$"),
    contact: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(_get_session),
):
    """List reservations with optional filters and pagination."""
    stmt = select(Reservation).options(selectinload(Reservation.table))
    count_stmt = select(func.count(Reservation.id))

    if status:
        stmt = stmt.where(Reservation.status == status)
        count_stmt = count_stmt.where(Reservation.status == status)
    if contact:
        stmt = stmt.where(Reservation.customer_contact == contact)
        count_stmt = count_stmt.where(Reservation.customer_contact == contact)
    if date_from:
        dt_from = datetime.strptime(date_from, "%Y-%m-%d")
        stmt = stmt.where(Reservation.reservation_time >= dt_from)
        count_stmt = count_stmt.where(Reservation.reservation_time >= dt_from)
    if date_to:
        dt_to = datetime.strptime(date_to, "%Y-%m-%d") + timedelta(days=1)
        stmt = stmt.where(Reservation.reservation_time < dt_to)
        count_stmt = count_stmt.where(Reservation.reservation_time < dt_to)

    total_result = await session.execute(count_stmt)
    total = total_result.scalar() or 0

    stmt = stmt.order_by(Reservation.reservation_time.desc())
    stmt = stmt.offset((page - 1) * per_page).limit(per_page)
    result = await session.execute(stmt)
    items = result.scalars().all()

    return ReservationListResponse(
        items=[ReservationResponse.model_validate(r) for r in items],
        total=total,
        page=page,
        per_page=per_page,
    )


# =============================================================================
# GET BY ID
# =============================================================================

@router.get("/{reservation_id}", response_model=ReservationResponse)
async def get_reservation(
    reservation_id: int,
    session: AsyncSession = Depends(_get_session),
):
    """Get a single reservation by ID."""
    stmt = select(Reservation).options(
        selectinload(Reservation.table)
    ).where(Reservation.id == reservation_id)
    result = await session.execute(stmt)
    reservation = result.scalars().first()

    if not reservation:
        raise HTTPException(404, "Reservation not found.")

    return ReservationResponse.model_validate(reservation)


# =============================================================================
# UPDATE
# =============================================================================

@router.patch("/{reservation_id}", response_model=ReservationResponse)
async def update_reservation(
    reservation_id: int,
    data: ReservationUpdate,
    session: AsyncSession = Depends(_get_session),
    queue: ArqRedis = Depends(get_queue_pool),
):
    """Update a reservation and enqueue calendar sync."""
    stmt = select(Reservation).options(
        selectinload(Reservation.table)
    ).where(Reservation.id == reservation_id)
    result = await session.execute(stmt)
    reservation = result.scalars().first()

    if not reservation:
        raise HTTPException(404, "Reservation not found.")

    update_data = data.model_dump(exclude_unset=True)

    # If changing time/guests, re-check availability
    if "reservation_time" in update_data or "guest_count" in update_data:
        new_time = update_data.get("reservation_time", reservation.reservation_time)
        new_guests = update_data.get("guest_count", reservation.guest_count)
        new_duration = update_data.get("duration_minutes", reservation.duration_minutes)
        end_time = new_time + timedelta(minutes=new_duration)

        overlap_stmt = select(Reservation).where(
            Reservation.table_id == reservation.table_id,
            Reservation.id != reservation_id,
            Reservation.status == "CONFIRMED",
            Reservation.reservation_time < end_time,
            Reservation.reservation_time + timedelta(minutes=new_duration) > new_time,
        )
        overlap_result = await session.execute(overlap_stmt)
        if overlap_result.scalars().first():
            raise HTTPException(409, "Time slot conflict with an existing reservation.")

    for key, value in update_data.items():
        setattr(reservation, key, value)

    await session.commit()
    await session.refresh(reservation, attribute_names=["table"])

    # Enqueue calendar sync
    await queue.enqueue_job("sync_reservation_calendar", reservation.id, "update")
    await logger.info("reservation.updated", reservation_id=reservation.id)

    return ReservationResponse.model_validate(reservation)


# =============================================================================
# CANCEL (soft delete)
# =============================================================================

@router.delete("/{reservation_id}", response_model=ReservationResponse)
async def cancel_reservation(
    reservation_id: int,
    session: AsyncSession = Depends(_get_session),
    queue: ArqRedis = Depends(get_queue_pool),
):
    """Cancel a reservation."""
    stmt = select(Reservation).options(
        selectinload(Reservation.table)
    ).where(Reservation.id == reservation_id)
    result = await session.execute(stmt)
    reservation = result.scalars().first()

    if not reservation:
        raise HTTPException(404, "Reservation not found.")
    if reservation.status == "CANCELLED":
        raise HTTPException(400, "Reservation is already cancelled.")

    reservation.status = "CANCELLED"
    await session.commit()
    await session.refresh(reservation, attribute_names=["table"])

    # Enqueue calendar sync (delete event)
    await queue.enqueue_job("sync_reservation_calendar", reservation.id, "cancel")
    await logger.info("reservation.cancelled", reservation_id=reservation.id)

    return ReservationResponse.model_validate(reservation)
