from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Appointment, AvailabilitySlot, Doctor, Patient


class AppointmentService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_appointment(self, patient_id: UUID, doctor_id: UUID, slot_id: UUID, reason: str) -> Appointment | None:
        patient = await self.session.get(Patient, patient_id)
        doctor = await self.session.get(Doctor, doctor_id)
        slot = await self.session.get(AvailabilitySlot, slot_id)

        if not patient or not doctor or not slot:
            return None
        if slot.is_booked:
            return None

        appointment = Appointment(
            patient_id=patient.id,
            doctor_id=doctor.id,
            slot_id=slot.id,
            reason=reason,
            status="scheduled",
            created_at=datetime.utcnow(),
        )
        slot.is_booked = True
        self.session.add(appointment)
        await self.session.commit()
        await self.session.refresh(appointment)
        return appointment
