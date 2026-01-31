from datetime import datetime, timedelta
from typing import List, Optional
from sqlalchemy import select, and_
from app.pc.infrastructure.database import DatabaseManager
from app.pc.infrastructure.config import settings
from app.client.rdb.models import Table, Reservation
from core.abstraction.interfaces import ITool

# Initialize DB Manager for tools (assuming shared settings)
# In a real scenario, we might inject this or use a context variable, 
# but for tools called by LangGraph, we often need a static or global access 
# or pass it via the state. For this reference, we'll instantiate/reuse.

# Note: We need a way to access the session. 
# We will assume the `Agent` passes the session or we create a new one per tool call.
# To keep tools simple and "stateless", we'll create a new session per call 
# using the global DB manager (which we need access to).

db_manager = DatabaseManager(settings.DATABASE_URL)

class CheckAvailability(ITool):
    name = "check_availability"
    description = "Check if there is a table available for a specific date, time and number of guests. Date format: YYYY-MM-DD, Time format: HH:MM"

    async def execute(self, date: str, time: str, guests: int) -> str:
        try:
           target_time = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
        except ValueError:
            return "Error: Invalid date or time format. Please use YYYY-MM-DD and HH:MM."

        # Reservation duration assumption: 2 hours
        end_time = target_time + timedelta(hours=2)

        async with db_manager.session_factory() as session:
            # 1. Find tables with enough capacity
            stmt_tables = select(Table).where(Table.capacity >= guests, Table.is_active == True)
            result_tables = await session.execute(stmt_tables)
            suitable_tables = result_tables.scalars().all()

            if not suitable_tables:
                return "No tables exist with sufficient capacity."

            available_tables = []
            for table in suitable_tables:
                # 2. Check overlap with existing reservations
                # Overlap logic: (StartA < EndB) and (EndA > StartB)
                stmt_overlap = select(Reservation).where(
                    Reservation.table_id == table.id,
                    Reservation.status == "CONFIRMED",
                    Reservation.reservation_time < end_time,
                    Reservation.reservation_time + timedelta(hours=2) > target_time
                )
                result_overlap = await session.execute(stmt_overlap)
                overlaps = result_overlap.scalars().first()

                if not overlaps:
                    available_tables.append(table)

            if available_tables:
                return f"Yes, we have availability for {guests} guests at {time} on {date}."
            else:
                return f"Sorry, we are fully booked at {time} on {date}."

class CreateReservation(ITool):
    name = "create_reservation"
    description = "Create a new reservation. Requires name, contact info, date (YYYY-MM-DD), time (HH:MM), and guest count."

    async def execute(self, name: str, contact: str, date: str, time: str, guests: int) -> str:
        try:
           target_time = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
        except ValueError:
            return "Error: Invalid date or time format. Please use YYYY-MM-DD and HH:MM."
        
        end_time = target_time + timedelta(hours=2)

        async with db_manager.session_factory() as session:
            # 1. Find best table (smallest capacity that fits)
            stmt_tables = select(Table).where(
                Table.capacity >= guests, 
                Table.is_active == True
            ).order_by(Table.capacity.asc())
            
            result_tables = await session.execute(stmt_tables)
            suitable_tables = result_tables.scalars().all()

            assigned_table = None
            for table in suitable_tables:
                stmt_overlap = select(Reservation).where(
                    Reservation.table_id == table.id,
                    Reservation.status == "CONFIRMED",
                    Reservation.reservation_time < end_time,
                    Reservation.reservation_time + timedelta(hours=2) > target_time
                )
                result_overlap = await session.execute(stmt_overlap)
                if not result_overlap.scalars().first():
                    assigned_table = table
                    break
            
            if not assigned_table:
                return "Failed to reserve: No table available for that time slot."

            # 2. Create Reservation
            new_res = Reservation(
                customer_name=name,
                customer_contact=contact,
                reservation_time=target_time,
                guest_count=guests,
                table_id=assigned_table.id
            )
            session.add(new_res)
            await session.commit()
            
            return f"Reservation confirmed for {name} ({guests} guests) on {date} at {time}. Table #{assigned_table.table_number}. We will contact you at {contact}."

class GetMyReservations(ITool):
    name = "get_my_reservations"
    description = "List all active reservations for a given contact number or email."

    async def execute(self, contact: str) -> str:
        async with db_manager.session_factory() as session:
            stmt = select(Reservation).where(
                Reservation.customer_contact == contact,
                Reservation.status == "CONFIRMED",
                Reservation.reservation_time >= datetime.utcnow()
            ).order_by(Reservation.reservation_time.asc())
            
            result = await session.execute(stmt)
            reservations = result.scalars().all()

            if not reservations:
                return f"No active reservations found for contact: {contact}"

            lines = [f"Found {len(reservations)} reservation(s):"]
            for r in reservations:
                lines.append(f"- ID {r.id}: {r.reservation_time.strftime('%Y-%m-%d %H:%M')} for {r.guest_count} guests.")
            
            return "\n".join(lines)

class CancelReservation(ITool):
    name = "cancel_reservation"
    description = "Cancel a reservation by its ID."

    async def execute(self, reservation_id: int) -> str:
        async with db_manager.session_factory() as session:
            stmt = select(Reservation).where(Reservation.id == reservation_id)
            result = await session.execute(stmt)
            reservation = result.scalars().first()

            if not reservation:
                return "Error: Reservation ID not found."
            
            if reservation.status == "CANCELLED":
                return "Reservation is already cancelled."

            reservation.status = "CANCELLED"
            await session.commit()
            
            return f"Reservation ID {reservation_id} has been successfully cancelled."
