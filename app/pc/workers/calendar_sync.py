"""
Calendar Sync Worker — Arq task for syncing reservations to external calendars.

Jobs:
    sync_reservation_calendar(ctx, reservation_id, action)
    resync_pending_calendars(ctx) — cron job to retry failed syncs
"""
import logging
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from app.pc.infrastructure.config import settings
from app.client.rdb.models import Reservation
from app.pc.services.calendar.calendar_service import CalendarSyncService

logger = logging.getLogger(__name__)

# Lazy-initialized singleton
_calendar_service: CalendarSyncService | None = None
_session_factory = None


def _get_calendar_service() -> CalendarSyncService:
    global _calendar_service
    if _calendar_service is None:
        _calendar_service = CalendarSyncService()
    return _calendar_service


def _get_session_factory():
    global _session_factory
    if _session_factory is None:
        engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
        _session_factory = async_sessionmaker(engine, expire_on_commit=False)
    return _session_factory


async def sync_reservation_calendar(ctx, reservation_id: int, action: str):
    """
    Arq worker task — sync a reservation to external calendars.

    Args:
        ctx: Arq context
        reservation_id: DB reservation ID
        action: "create" | "update" | "cancel"
    """
    logger.info(f"📅 Calendar sync job: reservation={reservation_id}, action={action}")

    session_factory = _get_session_factory()
    calendar = _get_calendar_service()

    async with session_factory() as session:
        stmt = select(Reservation).where(Reservation.id == reservation_id)
        result = await session.execute(stmt)
        reservation = result.scalars().first()

        if not reservation:
            logger.error(f"Reservation {reservation_id} not found for calendar sync")
            return

        try:
            if action == "create":
                external_id = await calendar.sync_create(reservation)
                if external_id:
                    reservation.external_calendar_id = external_id
                reservation.synced_at = datetime.utcnow()

            elif action == "update":
                await calendar.sync_update(reservation)
                reservation.synced_at = datetime.utcnow()

            elif action == "cancel":
                await calendar.sync_cancel(reservation)
                reservation.synced_at = datetime.utcnow()

            else:
                logger.warning(f"Unknown calendar sync action: {action}")
                return

            await session.commit()
            logger.info(f"✅ Calendar sync complete: reservation={reservation_id}, action={action}")

        except Exception as e:
            logger.error(f"❌ Calendar sync failed: reservation={reservation_id}, error={e}")
            raise


async def resync_pending_calendars(ctx):
    """
    Cron job — resync reservations that haven't been synced yet.
    Runs every 15 minutes to catch any failed syncs.
    """
    logger.info("🔄 Running calendar resync for pending reservations...")

    session_factory = _get_session_factory()
    calendar = _get_calendar_service()

    async with session_factory() as session:
        # Find confirmed reservations not yet synced
        stmt = select(Reservation).where(
            Reservation.status == "CONFIRMED",
            Reservation.synced_at.is_(None),
            Reservation.reservation_time > datetime.utcnow(),
        )
        result = await session.execute(stmt)
        pending = result.scalars().all()

        synced = 0
        for reservation in pending:
            try:
                external_id = await calendar.sync_create(reservation)
                if external_id:
                    reservation.external_calendar_id = external_id
                reservation.synced_at = datetime.utcnow()
                synced += 1
            except Exception as e:
                logger.error(f"Resync failed for reservation {reservation.id}: {e}")

        if synced:
            await session.commit()

        logger.info(f"🔄 Calendar resync complete: {synced}/{len(pending)} synced")
