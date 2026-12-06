from datetime import date, datetime, time, timedelta

import pytest

from agent.booking import TZ, AppointmentBook, parse_day, parse_time


def next_weekday(weekday: int) -> date:
    d = datetime.now(TZ).date() + timedelta(days=1)
    while d.weekday() != weekday:
        d += timedelta(days=1)
    return d


def test_full_day_has_sixteen_slots():
    monday = next_weekday(0)
    slots = AppointmentBook().slots_for(monday)
    assert len(slots) == 16
    assert slots[0] == time(10, 0)
    assert slots[-1] == time(17, 30)


def test_closed_on_sunday():
    assert AppointmentBook().slots_for(next_weekday(6)) == []


def test_booking_removes_slot():
    book = AppointmentBook()
    day = next_weekday(1)
    book.book("Ali", "+923001234567", "Dental check-up", day, time(11, 0))
    assert time(11, 0) not in book.slots_for(day)


def test_double_booking_is_rejected():
    book = AppointmentBook()
    day = next_weekday(2)
    book.book("Ali", "+923001234567", "Dental check-up", day, time(11, 0))
    with pytest.raises(ValueError):
        book.book("Sara", "+923331234567", "Follow-up visit", day, time(11, 0))


def test_off_grid_time_is_rejected():
    with pytest.raises(ValueError):
        AppointmentBook().book("Ali", "x", "Follow-up visit", next_weekday(3), time(11, 15))


def test_parse_day_words():
    today = datetime.now(TZ).date()
    assert parse_day("today") == today
    assert parse_day("Tomorrow") == today + timedelta(days=1)
    assert parse_day("2027-01-05") == date(2027, 1, 5)


def test_parse_time():
    assert parse_time("15:30") == time(15, 30)
