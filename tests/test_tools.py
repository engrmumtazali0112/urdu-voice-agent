import asyncio
from datetime import datetime, timedelta
from types import SimpleNamespace

from agent.booking import TZ, AppointmentBook
from agent.tools import register_tools


class FakeLLM:
    def __init__(self):
        self.handlers = {}
        self.pushed = []

    def register_function(self, name, handler):
        self.handlers[name] = handler

    async def push_frame(self, frame, direction):
        self.pushed.append(frame)


def call(llm, tool, **arguments):
    out = {}

    async def result_callback(result):
        out["result"] = result

    params = SimpleNamespace(arguments=arguments, result_callback=result_callback, llm=llm)
    asyncio.run(llm.handlers[tool](params))
    return out["result"]


def monday() -> str:
    d = datetime.now(TZ).date() + timedelta(days=1)
    while d.weekday() != 0:
        d += timedelta(days=1)
    return d.isoformat()


def test_check_then_book_then_slot_is_gone():
    llm, book = FakeLLM(), AppointmentBook()
    register_tools(llm, book, caller_phone="+923001234567")

    free = call(llm, "check_availability", day=monday())["free_slots"]
    assert "10:00" in free

    booked = call(llm, "book_appointment", name="Ali", service="Dental check-up", day=monday(), time="10:00")
    assert booked["booked"] is True
    assert book.appointments[0].phone == "+923001234567"

    assert "10:00" not in call(llm, "check_availability", day=monday())["free_slots"]


def test_booking_a_taken_slot_explains_why():
    llm, book = FakeLLM(), AppointmentBook()
    register_tools(llm, book, caller_phone="x")
    call(llm, "book_appointment", name="Ali", service="Dental check-up", day=monday(), time="10:00")
    again = call(llm, "book_appointment", name="Sara", service="Follow-up visit", day=monday(), time="10:00")
    assert again == {"booked": False, "reason": "That slot is not available."}


def test_bad_date_is_handled():
    llm = FakeLLM()
    register_tools(llm, AppointmentBook(), caller_phone="x")
    assert "error" in call(llm, "check_availability", day="next blue moon")


def test_end_call_hangs_up():
    llm = FakeLLM()
    register_tools(llm, AppointmentBook(), caller_phone="x")
    assert call(llm, "end_call") == {"ok": True}
    assert type(llm.pushed[0]).__name__ == "EndWorkerFrame"
