from datetime import datetime, UTC
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Appointment(Base):
    __tablename__ = "appointments"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    patient_id: Mapped[UUID] = mapped_column(ForeignKey("patients.id"), nullable=False)
    doctor_id: Mapped[UUID] = mapped_column(ForeignKey("doctors.id"), nullable=False)
    slot_id: Mapped[UUID | None] = mapped_column(ForeignKey("availability_slots.id"), nullable=True)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="scheduled", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="appointments")
    doctor: Mapped["Doctor"] = relationship(back_populates="appointments")
    slot: Mapped["AvailabilitySlot | None"] = relationship(back_populates="appointment")
    medical_record: Mapped["MedicalRecord | None"] = relationship(back_populates="appointment", cascade="all, delete-orphan")
