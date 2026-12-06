"""Appointment book for the demo clinic.

Kept in memory so the project runs with no database. Swap `AppointmentBook`
for your own storage (a calendar API, Postgres, a CRM) without touching the bot.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Karachi")

OPEN = time(10, 0)
CLOSE = time(18, 0)
SLOT_MINUTES = 30
CLOSED_DAYS = {6}  # Sunday

SERVICES = ["General consultation", "Dental check-up", "Skin consultation", "Follow-up visit"]
SERVICES_HINT = "One of: " + ", ".join(SERVICES)


@dataclass
class Appointment:
    name: str
    phone: str
    service: str
    start: datetime


@dataclass
class AppointmentBook:
    appointments: list[Appointment] = field(default_factory=list)

    def slots_for(self, day: date) -> list[time]:
        """Free 30-minute slots on a given day, skipping the past."""
        if day.weekday() in CLOSED_DAYS:
            return []
        taken = {a.start.time() for a in self.appointments if a.start.date() == day}
        now = datetime.now(TZ)
        slots = []
        t = datetime.combine(day, OPEN, TZ)
        end = datetime.combine(day, CLOSE, TZ)
        while t < end:
            if t.time() not in taken and t > now:
                slots.append(t.time())
            t += timedelta(minutes=SLOT_MINUTES)
        return slots

    def book(self, name: str, phone: str, service: str, day: date, at: time) -> Appointment:
        if at not in self.slots_for(day):
            raise ValueError("That slot is not available.")
        appt = Appointment(name=name, phone=phone, service=service, start=datetime.combine(day, at, TZ))
        self.appointments.append(appt)
        return appt


def parse_day(value: str) -> date:
    """Accepts YYYY-MM-DD, 'today' or 'tomorrow'."""
    today = datetime.now(TZ).date()
    v = value.strip().lower()
    if v == "today":
        return today
    if v == "tomorrow":
        return today + timedelta(days=1)
    return date.fromisoformat(v)


def parse_time(value: str) -> time:
    """Accepts 24-hour HH:MM."""
    return time.fromisoformat(value.strip())
