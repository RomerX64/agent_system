"""
Calendar Sync Service — Google Calendar + iCalendar (.ics) providers.

Provides a unified interface for syncing reservations to external calendars.
Google Calendar credentials via GOOGLE_SERVICE_ACCOUNT_JSON env var.
"""
import json
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


# =============================================================================
# PROVIDER INTERFACE
# =============================================================================

class CalendarProvider(ABC):
    """Abstract calendar provider interface."""

    @abstractmethod
    async def create_event(self, event_data: Dict[str, Any]) -> Optional[str]:
        """Create an event. Returns external event ID."""
        ...

    @abstractmethod
    async def update_event(self, external_id: str, event_data: Dict[str, Any]) -> bool:
        """Update an existing event."""
        ...

    @abstractmethod
    async def delete_event(self, external_id: str) -> bool:
        """Delete/cancel an event."""
        ...


# =============================================================================
# GOOGLE CALENDAR PROVIDER
# =============================================================================

class GoogleCalendarProvider(CalendarProvider):
    """
    Syncs reservation events with Google Calendar via Service Account.

    Requires:
        - GOOGLE_SERVICE_ACCOUNT_JSON: path to service account JSON or JSON string
        - GOOGLE_CALENDAR_ID: target calendar ID
    """

    def __init__(self, credentials_json: str, calendar_id: str):
        self._calendar_id = calendar_id
        self._service = None
        self._credentials_json = credentials_json

    def _get_service(self):
        """Lazy-init the Google Calendar API service."""
        if self._service:
            return self._service

        try:
            from google.oauth2.service_account import Credentials
            from googleapiclient.discovery import build

            # credentials_json can be a file path or raw JSON
            creds_data = self._credentials_json
            if creds_data.startswith("{"):
                info = json.loads(creds_data)
                credentials = Credentials.from_service_account_info(
                    info, scopes=["https://www.googleapis.com/auth/calendar"]
                )
            else:
                credentials = Credentials.from_service_account_file(
                    creds_data, scopes=["https://www.googleapis.com/auth/calendar"]
                )

            self._service = build("calendar", "v3", credentials=credentials)
            return self._service

        except Exception as e:
            logger.error(f"Failed to init Google Calendar service: {e}")
            raise

    async def create_event(self, event_data: Dict[str, Any]) -> Optional[str]:
        try:
            service = self._get_service()
            event = service.events().insert(
                calendarId=self._calendar_id, body=event_data
            ).execute()
            event_id = event.get("id")
            logger.info(f"📅 Google Calendar event created: {event_id}")
            return event_id
        except Exception as e:
            logger.error(f"Failed to create Google Calendar event: {e}")
            return None

    async def update_event(self, external_id: str, event_data: Dict[str, Any]) -> bool:
        try:
            service = self._get_service()
            service.events().update(
                calendarId=self._calendar_id, eventId=external_id, body=event_data
            ).execute()
            logger.info(f"📅 Google Calendar event updated: {external_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to update Google Calendar event: {e}")
            return False

    async def delete_event(self, external_id: str) -> bool:
        try:
            service = self._get_service()
            service.events().delete(
                calendarId=self._calendar_id, eventId=external_id
            ).execute()
            logger.info(f"📅 Google Calendar event deleted: {external_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete Google Calendar event: {e}")
            return False


# =============================================================================
# ICALENDAR PROVIDER
# =============================================================================

class ICalendarProvider(CalendarProvider):
    """
    Generates iCalendar (.ics) files for reservation events.
    These can be served as a URL for calendar apps to subscribe to.
    """

    def __init__(self, export_dir: str = "data/calendars"):
        import os
        self._export_dir = export_dir
        os.makedirs(export_dir, exist_ok=True)

    def _build_ics_event(self, event_data: Dict[str, Any]) -> str:
        """Build an iCalendar VEVENT string."""
        from datetime import timezone

        uid = event_data.get("uid", f"reservation-{event_data.get('id', 'unknown')}")
        summary = event_data.get("summary", "Reservation")
        description = event_data.get("description", "")
        start = event_data.get("start")
        end = event_data.get("end")
        location = event_data.get("location", "")

        # Format as iCalendar datetime
        def fmt_dt(dt):
            if isinstance(dt, str):
                dt = datetime.fromisoformat(dt)
            return dt.strftime("%Y%m%dT%H%M%S")

        lines = [
            "BEGIN:VEVENT",
            f"UID:{uid}@agent-system",
            f"DTSTART:{fmt_dt(start)}",
            f"DTEND:{fmt_dt(end)}",
            f"SUMMARY:{summary}",
            f"DESCRIPTION:{description}",
            f"LOCATION:{location}",
            f"DTSTAMP:{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}",
            "END:VEVENT",
        ]
        return "\r\n".join(lines)

    async def create_event(self, event_data: Dict[str, Any]) -> Optional[str]:
        try:
            uid = f"reservation-{event_data.get('id', 'unknown')}"
            ics_content = self._wrap_calendar([self._build_ics_event(event_data)])

            filepath = f"{self._export_dir}/{uid}.ics"
            with open(filepath, "w") as f:
                f.write(ics_content)

            logger.info(f"📄 iCalendar file created: {filepath}")
            return uid
        except Exception as e:
            logger.error(f"Failed to create iCal event: {e}")
            return None

    async def update_event(self, external_id: str, event_data: Dict[str, Any]) -> bool:
        # For iCal, recreate the file
        result = await self.create_event(event_data)
        return result is not None

    async def delete_event(self, external_id: str) -> bool:
        import os
        filepath = f"{self._export_dir}/{external_id}.ics"
        try:
            if os.path.exists(filepath):
                os.remove(filepath)
                logger.info(f"📄 iCalendar file deleted: {filepath}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete iCal file: {e}")
            return False

    def _wrap_calendar(self, events: list) -> str:
        """Wrap VEVENT(s) in a VCALENDAR."""
        header = "\r\n".join([
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Agent System//Reservations//EN",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
        ])
        footer = "END:VCALENDAR"
        body = "\r\n".join(events)
        return f"{header}\r\n{body}\r\n{footer}"


# =============================================================================
# CALENDAR SYNC SERVICE (Orchestrator)
# =============================================================================

class CalendarSyncService:
    """
    Orchestrates syncing reservations to all configured calendar providers.
    """

    def __init__(self):
        self._providers: list[CalendarProvider] = []
        self._init_providers()

    def _init_providers(self):
        """Initialize providers based on env config."""
        import os

        # Always enable iCalendar export
        self._providers.append(ICalendarProvider())

        # Google Calendar (optional)
        google_creds = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "")
        google_calendar_id = os.environ.get("GOOGLE_CALENDAR_ID", "")

        if google_creds and google_calendar_id:
            try:
                self._providers.append(
                    GoogleCalendarProvider(google_creds, google_calendar_id)
                )
                logger.info("✅ Google Calendar provider initialized")
            except Exception as e:
                logger.warning(f"Google Calendar provider skipped: {e}")
        else:
            logger.info("ℹ️ Google Calendar not configured (GOOGLE_SERVICE_ACCOUNT_JSON / GOOGLE_CALENDAR_ID)")

    def _reservation_to_event(self, reservation) -> Dict[str, Any]:
        """Convert a Reservation ORM object to a calendar event dict."""
        start_time = reservation.reservation_time
        end_time = start_time + timedelta(minutes=reservation.duration_minutes)

        return {
            "id": reservation.id,
            "uid": f"reservation-{reservation.id}",
            "summary": f"Reserva: {reservation.customer_name} ({reservation.guest_count} pax)",
            "description": (
                f"Cliente: {reservation.customer_name}\n"
                f"Contacto: {reservation.customer_contact}\n"
                f"Personas: {reservation.guest_count}\n"
                f"Notas: {reservation.notes or 'N/A'}\n"
                f"Pedidos especiales: {reservation.special_requests or 'N/A'}"
            ),
            "location": f"Mesa #{getattr(reservation, 'table', {})}" if hasattr(reservation, 'table') and reservation.table else "",
            "start": start_time.isoformat(),
            "end": end_time.isoformat(),
            # Google Calendar format
            "start_gcal": {"dateTime": start_time.isoformat(), "timeZone": "America/Argentina/Buenos_Aires"},
            "end_gcal": {"dateTime": end_time.isoformat(), "timeZone": "America/Argentina/Buenos_Aires"},
        }

    async def sync_create(self, reservation) -> Optional[str]:
        """Sync a new reservation to all providers."""
        event_data = self._reservation_to_event(reservation)
        external_id = None

        for provider in self._providers:
            try:
                result = await provider.create_event(
                    self._adapt_event(provider, event_data)
                )
                if isinstance(provider, GoogleCalendarProvider) and result:
                    external_id = result
            except Exception as e:
                logger.error(f"Calendar sync create failed for {type(provider).__name__}: {e}")

        return external_id

    async def sync_update(self, reservation) -> bool:
        """Sync an updated reservation to all providers."""
        event_data = self._reservation_to_event(reservation)
        success = True

        for provider in self._providers:
            try:
                ext_id = reservation.external_calendar_id or f"reservation-{reservation.id}"
                result = await provider.update_event(ext_id, self._adapt_event(provider, event_data))
                if not result:
                    success = False
            except Exception as e:
                logger.error(f"Calendar sync update failed for {type(provider).__name__}: {e}")
                success = False

        return success

    async def sync_cancel(self, reservation) -> bool:
        """Remove a cancelled reservation from all providers."""
        success = True

        for provider in self._providers:
            try:
                ext_id = reservation.external_calendar_id or f"reservation-{reservation.id}"
                result = await provider.delete_event(ext_id)
                if not result:
                    success = False
            except Exception as e:
                logger.error(f"Calendar sync cancel failed for {type(provider).__name__}: {e}")
                success = False

        return success

    def _adapt_event(self, provider: CalendarProvider, event_data: Dict) -> Dict:
        """Adapt event data for specific provider formats."""
        if isinstance(provider, GoogleCalendarProvider):
            return {
                "summary": event_data["summary"],
                "description": event_data["description"],
                "location": event_data.get("location", ""),
                "start": event_data["start_gcal"],
                "end": event_data["end_gcal"],
            }
        return event_data
