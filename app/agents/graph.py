"""LangGraph workflow for authenticated patient appointment conversations."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession
from typing_extensions import TypedDict

from app.agents.nlu import MessageUnderstanding, is_confirmation, understand_message
from app.tools.ai_tools import (
    book_appointment,
    cancel_appointment,
    check_availability,
    load_conversation_context,
    reschedule_appointment,
    save_conversation,
    search_departments,
    search_doctors,
    view_appointments,
    view_medical_records,
    view_prescription_history,
)


class AgentState(TypedDict, total=False):
    message: str
    response: str
    intent: str
    session: AsyncSession
    patient_id: UUID
    entities: dict[str, Any]
    context: list[dict[str, Any]]
    pending_action: dict[str, Any] | None
    missing_fields: list[str]
    error: str | None


def _entity_values(understanding: MessageUnderstanding, state: AgentState) -> dict[str, Any]:
    """Keep explicit API-provided values while replacing only absent fields from NLU."""
    values = {
        "doctor_name": understanding.doctor_name,
        "department_name": understanding.department_name,
        "specialization": understanding.specialization,
        "appointment_date": understanding.appointment_date,
        "availability_start_date": understanding.availability_start_date,
        "availability_end_date": understanding.availability_end_date,
        "appointment_time": understanding.appointment_time,
        "appointment_id": str(understanding.appointment_id) if understanding.appointment_id else None,
        "slot_id": str(understanding.slot_id) if understanding.slot_id else None,
        "appointment_reason": understanding.appointment_reason,
    }
    for field in values:
        if state.get(field) is not None:
            values[field] = str(state[field])
    return {key: value for key, value in values.items() if value is not None}


def _pending(intent: str, entities: dict[str, Any]) -> dict[str, Any]:
    return {"intent": intent, "entities": entities}


def _slot_summary(slot: dict[str, Any]) -> str:
    return f"{slot['appointment_date']} from {slot['start_time']} to {slot['end_time']}"


def _doctor_query(entities: dict[str, Any], message: str) -> str:
    return entities.get("doctor_name") or entities.get("department_name") or entities.get("specialization") or message


def build_graph() -> StateGraph:
    async def load_context(state: AgentState) -> dict[str, Any]:
        context = await load_conversation_context(state["patient_id"], state["session"])
        pending_action = None
        for entry in reversed(context):
            if entry["role"] == "assistant":
                pending_action = (entry.get("context_data") or {}).get("pending_action")
                break
        return {"context": context, "pending_action": pending_action, "missing_fields": [], "error": None}

    async def understand(state: AgentState) -> dict[str, Any]:
        confirmation = is_confirmation(state["message"])
        pending_action = state.get("pending_action")
        if pending_action and confirmation is True:
            return {
                "intent": pending_action["intent"],
                "entities": pending_action["entities"],
                "pending_action": {**pending_action, "confirmed": True},
            }
        if pending_action and confirmation is False:
            return {"intent": "confirmation_declined", "entities": {}, "pending_action": None}

        understanding = await understand_message(state["message"])
        if pending_action and pending_action["intent"] == "book_appointment" and understanding.appointment_time:
            entities = {**pending_action["entities"], "appointment_time": understanding.appointment_time}
            entities.pop("slot_id", None)
            return {"intent": "book_appointment", "entities": entities, "pending_action": None}
        return {"intent": understanding.intent, "entities": _entity_values(understanding, state), "pending_action": None}

    async def search_doctor_node(state: AgentState) -> dict[str, Any]:
        query = _doctor_query(state["entities"], state["message"])
        results = await search_doctors(query, state["session"])
        if not results["results"] and query != state["message"]:
            results = await search_doctors(state["message"], state["session"])
        if not results["results"]:
            return {"response": "I couldn't find a doctor matching that request."}
        doctors = "; ".join(
            (
                f"Dr. {item['name']} ({item['specialization']}, {item['department']}; "
                f"{item['experience_years']} years' experience; fee {item['consultation_fee']})"
            )
            for item in results["results"][:5]
        )
        return {"response": f"I found: {doctors}."}

    async def search_department_node(state: AgentState) -> dict[str, Any]:
        query = state["entities"].get("department_name") or state["message"]
        results = await search_departments(query, state["session"])
        if not results["results"]:
            return {"response": "I couldn't find a department matching that request."}
        departments = "; ".join(item["name"] for item in results["results"][:5])
        return {"response": f"I found these departments: {departments}."}

    async def check_availability_node(state: AgentState) -> dict[str, Any]:
        entities = state["entities"]
        query = entities.get("doctor_name") or entities.get("department_name") or entities.get("specialization") or ""
        doctors = await search_doctors(query, state["session"])
        if not doctors["results"]:
            return {"response": "I couldn't find a doctor matching that request. Please provide a doctor, department, or specialty."}
        doctor_slots: list[str] = []
        for doctor in doctors["results"][:5]:
            availability = await check_availability(
                doctor["id"],
                entities.get("appointment_date"),
                state["session"],
                start_date=entities.get("availability_start_date"),
                end_date=entities.get("availability_end_date"),
                start_time=entities.get("appointment_time"),
            )
            if availability["available_slots"]:
                slots = ", ".join(_slot_summary(slot) for slot in availability["available_slots"][:5])
                doctor_slots.append(f"Dr. {doctor['name']}: {slots}")
        if not doctor_slots:
            return {"response": "There are no genuinely available slots matching that request."}
        return {"response": "Available appointments: " + "; ".join(doctor_slots) + "."}

    async def book_appointment_node(state: AgentState) -> dict[str, Any]:
        entities = state["entities"]
        first_available = "first available" in state["message"].lower()
        if not entities.get("appointment_date") and not first_available:
            return {"response": "To book an appointment, please provide a date, or ask for the first available slot.", "missing_fields": ["appointment_date"]}

        if not (state.get("pending_action") or {}).get("confirmed"):
            doctors = await search_doctors(_doctor_query(entities, state["message"]), state["session"])
            if not doctors["results"]:
                return {"response": "I couldn't find a doctor matching that request."}
            doctor = doctors["results"][0]
            availability = await check_availability(
                doctor["id"],
                entities.get("appointment_date"),
                state["session"],
                start_date=entities.get("availability_start_date") or (date.today().isoformat() if first_available else None),
                end_date=entities.get("availability_end_date") or ((date.today() + timedelta(days=30)).isoformat() if first_available else None),
                start_time=entities.get("appointment_time"),
            )
            requested_slot = entities.get("slot_id")
            slots = availability["available_slots"]
            if requested_slot:
                slots = [slot for slot in slots if slot["id"] == requested_slot]
            if not slots:
                return {"response": "There is no available slot matching that request. Please choose another date or slot."}
            slot = slots[0]
            booking = {
                "doctor_id": doctor["id"],
                "doctor_name": doctor["name"],
                "slot_id": slot["id"],
                "appointment_date": slot["appointment_date"],
                "appointment_time": slot["start_time"],
                "appointment_reason": entities.get("appointment_reason") or "general consultation",
            }
            return {
                "response": (
                    f"I can book Dr. {doctor['name']} on {_slot_summary(slot)} for "
                    f"{booking['appointment_reason']}. Reply 'confirm' to book it."
                ),
                "pending_action": _pending("book_appointment", booking),
            }

        result = await book_appointment(
            str(state["patient_id"]), entities["doctor_id"], entities["slot_id"], entities["appointment_reason"], state["session"]
        )
        if result["status"] != "ok":
            return {"response": "That slot is no longer available, so I did not create an appointment.", "error": "booking_failed"}
        return {
            "response": f"Your appointment is booked for {entities['appointment_date']}. Appointment ID: {result['appointment_id']}.",
            "pending_action": None,
        }

    async def view_appointments_node(state: AgentState) -> dict[str, Any]:
        result = await view_appointments(str(state["patient_id"]), state["session"])
        if not result["appointments"]:
            return {"response": "You do not have any appointments on file."}
        appointments = "; ".join(
            f"{item['id']}: {item['status']} with {item['doctor_name']} on {item['appointment_date']} at {item['start_time']}"
            for item in result["appointments"][:10]
        )
        return {"response": f"Your appointments: {appointments}."}

    async def cancel_appointment_node(state: AgentState) -> dict[str, Any]:
        entities = state["entities"]
        appointment_id = entities.get("appointment_id")
        if not appointment_id:
            return {"response": "Please provide the appointment ID you want to cancel.", "missing_fields": ["appointment_id"]}
        if not (state.get("pending_action") or {}).get("confirmed"):
            return {
                "response": f"I will cancel appointment {appointment_id}. Reply 'confirm' to continue.",
                "pending_action": _pending("cancel_appointment", {"appointment_id": appointment_id}),
            }
        result = await cancel_appointment(appointment_id, str(state["patient_id"]), state["session"])
        if result["status"] == "ok":
            return {"response": "Your appointment was canceled.", "pending_action": None}
        return {"response": "I couldn't cancel that appointment. It may not exist, belong to you, or may already be canceled."}

    async def reschedule_appointment_node(state: AgentState) -> dict[str, Any]:
        entities = state["entities"]
        missing = [field for field in ("appointment_id", "appointment_date") if not entities.get(field)]
        if missing:
            return {"response": f"To reschedule, please provide: {', '.join(missing)}.", "missing_fields": missing}
        if not (state.get("pending_action") or {}).get("confirmed"):
            appointments = await view_appointments(str(state["patient_id"]), state["session"])
            appointment = next((item for item in appointments["appointments"] if item["id"] == entities["appointment_id"]), None)
            if not appointment or appointment["status"] == "canceled":
                return {"response": "I couldn't find an active appointment with that ID."}
            availability = await check_availability(appointment["doctor_id"], entities["appointment_date"], state["session"])
            slots = availability["available_slots"]
            if entities.get("slot_id"):
                slots = [slot for slot in slots if slot["id"] == entities["slot_id"]]
            if not slots:
                return {"response": "That doctor has no available slots on the requested date."}
            slot = slots[0]
            action = {"appointment_id": appointment["id"], "slot_id": slot["id"], "appointment_date": slot["appointment_date"]}
            return {
                "response": f"I can move appointment {appointment['id']} to {_slot_summary(slot)}. Reply 'confirm' to reschedule it.",
                "pending_action": _pending("reschedule_appointment", action),
            }
        result = await reschedule_appointment(
            entities["appointment_id"], entities["slot_id"], str(state["patient_id"]), state["session"]
        )
        if result["status"] == "ok":
            return {"response": f"Your appointment was rescheduled to {entities['appointment_date']}.", "pending_action": None}
        return {"response": "I couldn't reschedule that appointment because the requested slot is unavailable or invalid."}

    async def medical_records_node(state: AgentState) -> dict[str, Any]:
        records = (await view_medical_records(str(state["patient_id"]), state["session"]))["records"]
        if not records:
            return {"response": "No medical records were found."}
        return {"response": "Medical records: " + "; ".join(record["diagnosis"] or "no diagnosis recorded" for record in records[:5]) + "."}

    async def prescription_history_node(state: AgentState) -> dict[str, Any]:
        prescriptions = (await view_prescription_history(str(state["patient_id"]), state["session"]))["prescriptions"]
        if not prescriptions:
            return {"response": "No prescription history was found."}
        return {"response": "Prescription history: " + "; ".join(
            f"{item['medicine']} ({item['dosage']}, {item['duration']})" for item in prescriptions[:10]
        ) + "."}

    async def declined_node(_: AgentState) -> dict[str, Any]:
        return {"response": "Okay, I did not make any changes."}

    async def help_node(_: AgentState) -> dict[str, Any]:
        return {"response": "I can find doctors or departments, check availability, book or change appointments, and show your appointments, medical records, or prescription history."}

    async def save_conversation_node(state: AgentState) -> dict[str, Any]:
        await save_conversation(str(state["patient_id"]), state["message"], "user", state["session"], commit=False)
        await save_conversation(
            str(state["patient_id"]), state["response"], "assistant", state["session"],
            context_data={"pending_action": state.get("pending_action")} if state.get("pending_action") else None,
            commit=False,
        )
        await state["session"].commit()
        return {}

    workflow = StateGraph(AgentState)
    workflow.add_node("load_context", load_context)
    workflow.add_node("understand", understand)
    handlers = {
        "search_doctor": search_doctor_node,
        "search_department": search_department_node,
        "check_availability": check_availability_node,
        "book_appointment": book_appointment_node,
        "view_appointments": view_appointments_node,
        "cancel_appointment": cancel_appointment_node,
        "reschedule_appointment": reschedule_appointment_node,
        "view_medical_records": medical_records_node,
        "view_prescription_history": prescription_history_node,
        "confirmation_declined": declined_node,
        "general_appointment_help": help_node,
    }
    for name, handler in handlers.items():
        workflow.add_node(name, handler)
    workflow.add_node("save_conversation", save_conversation_node)
    workflow.add_edge(START, "load_context")
    workflow.add_edge("load_context", "understand")
    workflow.add_conditional_edges("understand", lambda state: state["intent"], {name: name for name in handlers})
    for name in handlers:
        workflow.add_edge(name, "save_conversation")
    workflow.add_edge("save_conversation", END)
    return workflow
