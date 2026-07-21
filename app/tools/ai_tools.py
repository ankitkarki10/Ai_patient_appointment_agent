from __future__ import annotations

from datetime import date, time
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Appointment, AvailabilitySlot, Conversation, Department, Doctor, DoctorSchedule, MedicalRecord, Prescription, User
from app.services.appointment_service import AppointmentService


_SPECIALTY_ALIASES = {
    "heart": "cardiology",
    "cardiologist": "cardiology",
    "cardiac": "cardiology",
    "skin": "dermatology",
    "dermatologist": "dermatology",
    "child": "pediatrics",
    "children": "pediatrics",
    "pediatrician": "pediatrics",
    "bone": "orthopedics",
    "orthopedic": "orthopedics",
    "brain": "neurology",
    "neurologist": "neurology",
    "eye": "ophthalmology",
    "ent": "otolaryngology",
    "mental health": "psychiatry",
}

_SEARCH_NOISE = {
    "a", "an", "and", "department", "doctor", "doctors", "find", "for", "i", "in", "me", "need", "of",
    "please", "show", "specialist", "the", "to",
}


def _as_uuid(value: UUID | str) -> UUID:
    return value if isinstance(value, UUID) else UUID(value)


def _doctor_search_terms(query: str, department: str | None, specialization: str | None) -> list[str]:
    """Extract searchable clinical terms from a patient-facing request."""
    source = " ".join(value for value in (query, department or "", specialization or "") if value).lower()
    normalized = " ".join(source.replace("-", " ").split())
    terms: set[str] = set()
    for alias, canonical in _SPECIALTY_ALIASES.items():
        if alias in normalized:
            terms.add(alias)
            terms.add(canonical)
    terms.update(word for word in normalized.split() if len(word) > 1 and word not in _SEARCH_NOISE)
    return sorted(terms)


async def search_doctors(
    query: str = "",
    session: AsyncSession | None = None,
    *,
    department: str | None = None,
    specialization: str | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    """Search active doctors by name, department, or clinical specialization."""
    if session is None:
        raise ValueError("A database session is required")
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")

    terms = _doctor_search_terms(query, department, specialization)
    stmt = (
        select(Doctor, User, Department)
        .join(User, Doctor.user_id == User.id)
        .join(Department, Doctor.department_id == Department.id)
        .where(User.is_active.is_(True))
        .order_by(Department.name, User.last_name, User.first_name)
        .limit(limit)
    )
    if terms:
        matches = []
        for term in terms:
            like_term = f"%{term}%"
            matches.extend(
                (
                    User.first_name.ilike(like_term),
                    User.last_name.ilike(like_term),
                    Department.name.ilike(like_term),
                    Doctor.specialization.ilike(like_term),
                )
            )
        stmt = stmt.where(or_(*matches))
    result = await session.execute(stmt)
    rows = result.all()
    doctors = [
        {
            "id": str(doctor.id),
            "name": f"{user.first_name} {user.last_name}",
            "specialization": doctor.specialization,
            "department": department.name,
            "experience_years": doctor.experience_years,
            "consultation_fee": doctor.consultation_fee,
            "phone": user.phone,
        }
        for doctor, user, department in rows
    ]
    return {
        "status": "ok",
        "query": query,
        "criteria": {"department": department, "specialization": specialization, "terms": terms},
        "results": doctors,
    }


async def search_departments(query: str, session: AsyncSession | None = None) -> dict[str, Any]:
    """Search departments, or list all departments for a general discovery request."""
    if session is None:
        raise ValueError("A database session is required")

    terms = _doctor_search_terms(query, None, None)
    # Common department-discovery wording carries no search criterion.
    generic_request = not terms or all(term in {"available", "departments", "what"} for term in terms)
    stmt = select(Department).order_by(Department.name)
    if not generic_request:
        matches = []
        for term in terms:
            like_term = f"%{term}%"
            matches.extend((Department.name.ilike(like_term), Department.description.ilike(like_term)))
        stmt = stmt.where(or_(*matches))
    result = await session.execute(stmt)
    departments = [
        {"id": str(department.id), "name": department.name, "description": department.description}
        for department in result.scalars().all()
    ]
    return {"status": "ok", "query": query, "results": departments}


async def check_availability(
    doctor_id: str,
    appointment_date: str | None,
    session: AsyncSession | None = None,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
    start_time: str | None = None,
) -> dict[str, Any]:
    """Return slots that are unbooked and not attached to an active appointment."""
    if session is None:
        raise ValueError("A database session is required")

    parsed_date = date.fromisoformat(appointment_date) if appointment_date else None
    parsed_start_date = date.fromisoformat(start_date) if start_date else parsed_date
    parsed_end_date = date.fromisoformat(end_date) if end_date else parsed_date
    parsed_time = time.fromisoformat(start_time) if start_time else None
    stmt = (
        select(AvailabilitySlot)
        .join(DoctorSchedule)
        .outerjoin(Appointment, Appointment.slot_id == AvailabilitySlot.id)
        .where(
            DoctorSchedule.doctor_id == _as_uuid(doctor_id),
            AvailabilitySlot.is_booked.is_(False),
            or_(Appointment.id.is_(None), Appointment.status == "canceled"),
        )
        .order_by(AvailabilitySlot.appointment_date, AvailabilitySlot.start_time)
    )
    if parsed_start_date:
        stmt = stmt.where(AvailabilitySlot.appointment_date >= max(parsed_start_date, date.today()))
    else:
        stmt = stmt.where(AvailabilitySlot.appointment_date >= date.today())
    if parsed_end_date:
        stmt = stmt.where(AvailabilitySlot.appointment_date <= parsed_end_date)
    if parsed_time:
        stmt = stmt.where(AvailabilitySlot.start_time == parsed_time)
    result = await session.execute(stmt)
    slots = result.scalars().all()
    available_slots = [
        {
            "id": str(slot.id),
            "appointment_date": str(slot.appointment_date),
            "start_time": str(slot.start_time),
            "end_time": str(slot.end_time),
        }
        for slot in slots
    ]
    return {
        "status": "ok",
        "doctor_id": doctor_id,
        "date": appointment_date,
        "start_date": start_date,
        "end_date": end_date,
        "start_time": start_time,
        "available_slots": available_slots,
    }


async def book_appointment(patient_id: str, doctor_id: str, slot_id: str, reason: str, session: AsyncSession | None = None) -> dict[str, Any]:
    if session is None:
        return {"status": "error", "message": "No database session available"}

    service = AppointmentService(session)
    appointment = await service.create_appointment(
        patient_id=_as_uuid(patient_id),
        doctor_id=_as_uuid(doctor_id),
        slot_id=_as_uuid(slot_id),
        reason=reason,
    )
    if appointment:
        return {"status": "ok", "appointment_id": str(appointment.id)}
    return {"status": "error", "message": "Slot is unavailable or entities do not exist"}


async def cancel_appointment(
    appointment_id: str, patient_id: str, session: AsyncSession | None = None
) -> dict[str, Any]:
    if session is None:
        return {"status": "error", "message": "No database session available"}

    service = AppointmentService(session)
    appointment = await service.cancel_appointment(_as_uuid(appointment_id), _as_uuid(patient_id))
    if appointment:
        return {"status": "ok", "appointment_id": str(appointment.id)}
    return {"status": "error", "message": "Appointment not found"}


async def reschedule_appointment(
    appointment_id: str, new_slot_id: str, patient_id: str, session: AsyncSession | None = None
) -> dict[str, Any]:
    if session is None:
        return {"status": "error", "message": "No database session available"}

    service = AppointmentService(session)
    appointment = await service.reschedule_appointment(_as_uuid(appointment_id), _as_uuid(new_slot_id), _as_uuid(patient_id))
    if appointment:
        return {"status": "ok", "appointment_id": str(appointment.id)}
    return {"status": "error", "message": "Appointment or slot not found"}


async def view_appointments(patient_id: str, session: AsyncSession | None = None) -> dict[str, Any]:
    if session is None:
        raise ValueError("A database session is required")

    stmt = (
        select(Appointment)
        .options(selectinload(Appointment.slot), selectinload(Appointment.doctor).selectinload(Doctor.user))
        .where(Appointment.patient_id == _as_uuid(patient_id))
        .order_by(Appointment.created_at.desc())
    )
    result = await session.execute(stmt)
    appointments = [
        {
            "id": str(appointment.id),
            "status": appointment.status,
            "reason": appointment.reason,
            "appointment_date": str(appointment.slot.appointment_date) if appointment.slot else None,
            "start_time": str(appointment.slot.start_time) if appointment.slot else None,
            "doctor_name": f"Dr. {appointment.doctor.user.first_name} {appointment.doctor.user.last_name}",
            "doctor_id": str(appointment.doctor_id),
        }
        for appointment in result.scalars().all()
    ]
    return {"status": "ok", "patient_id": patient_id, "appointments": appointments}


async def view_medical_records(patient_id: str, session: AsyncSession | None = None) -> dict[str, Any]:
    if session is None:
        raise ValueError("A database session is required")

    stmt = (
        select(MedicalRecord)
        .join(Appointment, MedicalRecord.appointment_id == Appointment.id)
        .where(Appointment.patient_id == _as_uuid(patient_id))
    )
    result = await session.execute(stmt)
    records = [
        {"id": str(record.id), "diagnosis": record.diagnosis, "notes": record.notes}
        for record in result.scalars().all()
    ]
    return {"status": "ok", "patient_id": patient_id, "records": records}


async def view_prescription_history(patient_id: str, session: AsyncSession | None = None) -> dict[str, Any]:
    if session is None:
        raise ValueError("A database session is required")

    stmt = (
        select(Prescription)
        .join(MedicalRecord, Prescription.medical_record_id == MedicalRecord.id)
        .join(Appointment, MedicalRecord.appointment_id == Appointment.id)
        .where(Appointment.patient_id == _as_uuid(patient_id))
    )
    result = await session.execute(stmt)
    prescriptions = [
        {"id": str(prescription.id), "medicine": prescription.medicine, "dosage": prescription.dosage, "duration": prescription.duration}
        for prescription in result.scalars().all()
    ]
    return {"status": "ok", "patient_id": patient_id, "prescriptions": prescriptions}


async def load_conversation_context(patient_id: UUID | str, session: AsyncSession | None = None) -> list[dict[str, Any]]:
    if session is None:
        return []

    stmt = select(Conversation).where(Conversation.patient_id == _as_uuid(patient_id)).order_by(Conversation.timestamp.desc()).limit(5)
    result = await session.execute(stmt)
    entries = result.scalars().all()
    return [
        {"role": entry.role, "message": entry.message, "context_data": entry.context_data}
        for entry in reversed(entries)
    ]


async def save_conversation(
    patient_id: str,
    message: str,
    role: str,
    session: AsyncSession | None = None,
    context_data: dict[str, Any] | None = None,
    *,
    commit: bool = True,
) -> dict[str, Any]:
    if session is None:
        raise ValueError("A database session is required")

    conversation = Conversation(patient_id=_as_uuid(patient_id), message=message, role=role, context_data=context_data)
    session.add(conversation)
    if commit:
        await session.commit()
    return {"status": "ok", "saved": True}
