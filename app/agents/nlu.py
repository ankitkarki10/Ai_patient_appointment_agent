"""Natural-language understanding for the appointment graph.

The Groq model is used when configured.  The local parser is deliberately kept as
a deterministic fallback so essential appointment workflows remain available when
the model provider is temporarily unavailable.
"""

from __future__ import annotations

import re
from datetime import date, time, timedelta
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.config import settings


Intent = Literal[
    "search_doctor",
    "search_department",
    "check_availability",
    "book_appointment",
    "view_appointments",
    "cancel_appointment",
    "reschedule_appointment",
    "view_medical_records",
    "view_prescription_history",
    "general_appointment_help",
]


class MessageUnderstanding(BaseModel):
    intent: Intent = "general_appointment_help"
    doctor_name: str | None = Field(default=None, max_length=200)
    department_name: str | None = Field(default=None, max_length=150)
    specialization: str | None = Field(default=None, max_length=150)
    appointment_date: str | None = None
    availability_start_date: str | None = None
    availability_end_date: str | None = None
    appointment_time: str | None = None
    appointment_id: UUID | None = None
    slot_id: UUID | None = None
    appointment_reason: str | None = Field(default=None, max_length=500)


_SPECIALTY_TERMS = {
    "heart": "cardiology", "cardiologist": "cardiology", "cardiac": "cardiology",
    "skin": "dermatology", "dermatologist": "dermatology",
    "child": "pediatrics", "children": "pediatrics", "pediatrician": "pediatrics",
    "bone": "orthopedics", "orthopedic": "orthopedics",
    "brain": "neurology", "neurologist": "neurology",
    "eye": "ophthalmology", "mental health": "psychiatry",
}


def _date_range_from_message(message: str) -> tuple[str | None, str | None]:
    match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", message)
    if match:
        try:
            requested_date = date.fromisoformat(match.group(1)).isoformat()
            return requested_date, requested_date
        except ValueError:
            return None, None
    lower = message.lower()
    if "tomorrow" in lower:
        requested_date = (date.today() + timedelta(days=1)).isoformat()
        return requested_date, requested_date
    if "today" in lower:
        requested_date = date.today().isoformat()
        return requested_date, requested_date
    if "this week" in lower:
        today = date.today()
        return (today - timedelta(days=today.weekday())).isoformat(), (today + timedelta(days=6 - today.weekday())).isoformat()
    next_day = re.search(r"\bnext\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", lower)
    if next_day:
        weekdays = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
        target = weekdays.index(next_day.group(1))
        delta = (target - date.today().weekday()) % 7 or 7
        requested_date = (date.today() + timedelta(days=delta)).isoformat()
        return requested_date, requested_date
    return None, None


def _time_from_message(message: str) -> str | None:
    match = re.search(r"\b(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", message, re.IGNORECASE)
    if match:
        hour, minute = int(match.group(1)), int(match.group(2) or 0)
        if not 1 <= hour <= 12 or minute > 59:
            return None
        if match.group(3).lower() == "pm" and hour != 12:
            hour += 12
        if match.group(3).lower() == "am" and hour == 12:
            hour = 0
        return time(hour, minute).isoformat(timespec="minutes")
    match = re.search(r"\b(?:at\s+)?([01]?\d|2[0-3]):([0-5]\d)\b", message)
    if match:
        return f"{int(match.group(1)):02d}:{match.group(2)}"
    return None


def _id_after(label: str, message: str) -> UUID | None:
    match = re.search(rf"\b{label}\s*(?:id)?\s*[:#]?\s*([0-9a-f-]{{36}})\b", message, re.IGNORECASE)
    if not match:
        return None
    try:
        return UUID(match.group(1))
    except ValueError:
        return None


def _fallback_understanding(message: str) -> MessageUnderstanding:
    lower = message.lower()
    if any(word in lower for word in ("reschedule", "move appointment", "change appointment")):
        intent: Intent = "reschedule_appointment"
    elif any(word in lower for word in ("cancel", "remove appointment")):
        intent = "cancel_appointment"
    elif any(word in lower for word in ("book", "schedule", "reserve", "make an appointment")):
        intent = "book_appointment"
    elif any(word in lower for word in ("availability", "available", "open slot", "free slot")):
        intent = "check_availability"
    elif any(word in lower for word in ("prescription", "medication", "medicine")):
        intent = "view_prescription_history"
    elif any(word in lower for word in ("medical record", "medical history", "health record")):
        intent = "view_medical_records"
    elif any(word in lower for word in ("my appointments", "my visits", "upcoming appointment", "list appointments")):
        intent = "view_appointments"
    elif any(word in lower for word in ("department", "specialty", "speciality")):
        intent = "search_department"
    elif (
        any(word in lower for word in ("doctor", "physician", "specialist", "dr."))
        or re.search(r"\b[a-z]+(?:ologist|iatrist|ician)\b", lower)
    ):
        intent = "search_doctor"
    else:
        intent = "general_appointment_help"

    doctor_match = re.search(
        r"\b(?:dr\.?|doctor)\s+([A-Za-z][A-Za-z'\-]*(?:\s+[A-Za-z][A-Za-z'\-]*){0,2})",
        message,
        re.IGNORECASE,
    )
    doctor_name = doctor_match.group(1).strip() if doctor_match else None
    if doctor_name:
        doctor_name = re.split(r"\s+(?:on|at|for|in|tomorrow|today)\b", doctor_name, flags=re.IGNORECASE)[0]
    reason_match = re.search(r"\b(?:for|about)\s+(.+?)(?:\s+on\s+\d{4}-\d{2}-\d{2})?$", message, re.IGNORECASE)
    reason = reason_match.group(1).strip(" .") if reason_match else None
    start_date, end_date = _date_range_from_message(message)
    specialization = next((canonical for term, canonical in _SPECIALTY_TERMS.items() if term in lower), None)
    return MessageUnderstanding(
        intent=intent,
        doctor_name=doctor_name,
        department_name=specialization,
        specialization=specialization,
        appointment_date=start_date if start_date == end_date else None,
        availability_start_date=start_date,
        availability_end_date=end_date,
        appointment_time=_time_from_message(message),
        appointment_id=_id_after("appointment", message),
        slot_id=_id_after("slot", message),
        appointment_reason=reason,
    )


async def understand_message(message: str) -> MessageUnderstanding:
    """Return validated intent and entities, using the configured LLM when possible."""
    fallback = _fallback_understanding(message)
    if not settings.groq_api_key:
        return fallback

    try:
        from langchain_groq import ChatGroq

        model = ChatGroq(model=settings.ai_model, api_key=settings.groq_api_key, temperature=0)
        structured_model = model.with_structured_output(MessageUnderstanding)
        result = await structured_model.ainvoke(
            "Extract only appointment-management intent and fields from this patient message. "
            "Use ISO dates where stated; do not invent identifiers, names, dates, or reasons.\n\n"
            f"Patient message: {message}"
        )
        if isinstance(result, MessageUnderstanding):
            return result
    except Exception:
        # A provider outage must not turn a routine booking request into a failed API call.
        pass
    return fallback


def is_confirmation(message: str) -> bool | None:
    normalized = re.sub(r"[^a-z ]", "", message.lower()).strip()
    if normalized in {"yes", "confirm", "confirmed", "please confirm", "go ahead", "do it", "okay", "ok"}:
        return True
    if normalized in {"no", "cancel", "never mind", "nevermind", "stop", "do not"}:
        return False
    return None
