from typing import Any


def search_doctors(query: str) -> dict[str, Any]:
    return {"status": "ok", "query": query, "results": []}


def check_availability(doctor_id: str, date: str) -> dict[str, Any]:
    return {"status": "ok", "doctor_id": doctor_id, "date": date, "available": True}


def book_appointment(patient_id: str, doctor_id: str, slot_id: str, reason: str) -> dict[str, Any]:
    return {"status": "ok", "patient_id": patient_id, "doctor_id": doctor_id, "slot_id": slot_id, "reason": reason}


def cancel_appointment(appointment_id: str) -> dict[str, Any]:
    return {"status": "ok", "appointment_id": appointment_id}


def reschedule_appointment(appointment_id: str, new_slot_id: str) -> dict[str, Any]:
    return {"status": "ok", "appointment_id": appointment_id, "new_slot_id": new_slot_id}


def patient_history(patient_id: str) -> dict[str, Any]:
    return {"status": "ok", "patient_id": patient_id, "history": []}
