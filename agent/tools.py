"""Tools the LLM can call during the conversation."""

from __future__ import annotations

from pipecat.adapters.llm.schemas.function_schema import FunctionSchema
from pipecat.adapters.llm.schemas.tools_schema import ToolsSchema
from pipecat.frames.frames import EndWorkerFrame
from pipecat.processors.frame_processor import FrameDirection
from pipecat.services.llm_service import FunctionCallParams

from .booking import SERVICES, AppointmentBook, parse_day, parse_time

check_availability = FunctionSchema(
    name="check_availability",
    description="List free appointment times for a day.",
    properties={
        "day": {"type": "string", "description": "YYYY-MM-DD, 'today' or 'tomorrow'"},
    },
    required=["day"],
)

book_appointment = FunctionSchema(
    name="book_appointment",
    description="Book an appointment once the caller has confirmed every detail.",
    properties={
        "name": {
            "type": "string",
            "description": "Caller's name in English letters, with the usual Pakistani spelling (e.g. Saad Umar, not سعد or Omar)",
        },
        "service": {"type": "string", "enum": SERVICES, "description": "The service, exactly as listed"},
        "day": {"type": "string", "description": "YYYY-MM-DD, 'today' or 'tomorrow'"},
        "time": {"type": "string", "description": "24-hour HH:MM, one of the free slots"},
    },
    required=["name", "service", "day", "time"],
)

end_call = FunctionSchema(
    name="end_call",
    description="Hang up after saying goodbye, when the caller has nothing else to ask.",
    properties={},
    required=[],
)

TOOLS = ToolsSchema(standard_tools=[check_availability, book_appointment, end_call])


def register_tools(llm, book: AppointmentBook, caller_phone: str) -> None:
    async def on_check_availability(params: FunctionCallParams):
        try:
            day = parse_day(params.arguments["day"])
        except ValueError:
            await params.result_callback({"error": "Could not understand the date."})
            return
        slots = [t.strftime("%H:%M") for t in book.slots_for(day)]
        await params.result_callback({"day": day.isoformat(), "free_slots": slots})

    async def on_book_appointment(params: FunctionCallParams):
        a = params.arguments
        try:
            appt = book.book(
                name=a["name"],
                phone=caller_phone,
                service=a["service"],
                day=parse_day(a["day"]),
                at=parse_time(a["time"]),
            )
        except ValueError as e:
            await params.result_callback({"booked": False, "reason": str(e)})
            return
        await params.result_callback(
            {
                "booked": True,
                "name": appt.name,
                "when": appt.start.strftime("%A %d %B, %H:%M"),
                "service": appt.service,
            }
        )

    async def on_end_call(params: FunctionCallParams):
        await params.result_callback({"ok": True})
        await params.llm.push_frame(EndWorkerFrame(), FrameDirection.UPSTREAM)

    llm.register_function("check_availability", on_check_availability)
    llm.register_function("book_appointment", on_book_appointment)
    llm.register_function("end_call", on_end_call)
