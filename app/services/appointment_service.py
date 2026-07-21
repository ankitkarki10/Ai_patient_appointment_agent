from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from app.models import Appointment, AuditLog, AvailabilitySlot, Doctor, Patient


class AppointmentService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_appointment(self, patient_id: UUID, doctor_id: UUID, slot_id: UUID, reason: str) -> Appointment | None:
        patient = await self.session.get(Patient, patient_id)
        doctor = await self.session.get(Doctor, doctor_id)
        slot = await self.session.scalar(
            select(AvailabilitySlot)
            .options(selectinload(AvailabilitySlot.schedule))
            .where(AvailabilitySlot.id == slot_id)
        )

        if not patient or not doctor or not slot or slot.schedule.doctor_id != doctor_id:
            return None
        reservation = await self.session.execute(
            update(AvailabilitySlot)
            .where(AvailabilitySlot.id == slot_id, AvailabilitySlot.is_booked.is_(False))
            .values(is_booked=True)
        )
        if reservation.rowcount != 1:
            return None

        appointment = Appointment(
            patient_id=patient.id,
            doctor_id=doctor.id,
            slot_id=slot.id,
            reason=reason,
            status="scheduled",
            created_at=datetime.now(UTC),
        )
        self.session.add(appointment)
        self.session.add(
            AuditLog(
                user_id=patient.user_id,
                action=f"Booked appointment with doctor {doctor.id} for slot {slot.id}",
            )
        )
        await self.session.commit()
        await self.session.refresh(appointment)
        return appointment

    async def cancel_appointment(self, appointment_id: UUID, patient_id: UUID | None = None) -> Appointment | None:
        appointment = await self.session.scalar(
            select(Appointment).options(selectinload(Appointment.slot)).where(Appointment.id == appointment_id)
        )
        if not appointment or (patient_id is not None and appointment.patient_id != patient_id):
            return None
        if appointment.status == "canceled":
            return None

        appointment.status = "canceled"
        if appointment.slot:
            appointment.slot.is_booked = False
        await self.session.commit()
        await self.session.refresh(appointment)
        return appointment

    async def reschedule_appointment(
        self, appointment_id: UUID, new_slot_id: UUID, patient_id: UUID | None = None
    ) -> Appointment | None:
        appointment = await self.session.scalar(
            select(Appointment).options(selectinload(Appointment.slot)).where(Appointment.id == appointment_id)
        )
        new_slot = await self.session.scalar(
            select(AvailabilitySlot)
            .options(selectinload(AvailabilitySlot.schedule))
            .where(AvailabilitySlot.id == new_slot_id)
        )
        if not appointment or not new_slot or (patient_id is not None and appointment.patient_id != patient_id):
            return None
        if appointment.status == "canceled" or new_slot.schedule.doctor_id != appointment.doctor_id:
            return None

        reservation = await self.session.execute(
            update(AvailabilitySlot)
            .where(AvailabilitySlot.id == new_slot_id, AvailabilitySlot.is_booked.is_(False))
            .values(is_booked=True)
        )
        if reservation.rowcount != 1:
            return None

        if appointment.slot:
            appointment.slot.is_booked = False
        appointment.slot_id = new_slot.id
        appointment.status = "rescheduled"
        await self.session.commit()
        await self.session.refresh(appointment)
        return appointment
