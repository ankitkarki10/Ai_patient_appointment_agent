from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class MedicalRecord(Base):
    __tablename__ = "medical_records"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    appointment_id: Mapped[UUID] = mapped_column(ForeignKey("appointments.id"), unique=True, nullable=False)
    diagnosis: Mapped[str | None] = mapped_column(String(500), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    appointment: Mapped["Appointment"] = relationship(back_populates="medical_record")
    prescriptions: Mapped[list["Prescription"]] = relationship(back_populates="medical_record", cascade="all, delete-orphan")
