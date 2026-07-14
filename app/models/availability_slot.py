from datetime import date, time
from uuid import UUID, uuid4

from sqlalchemy import Boolean, Date, ForeignKey, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class AvailabilitySlot(Base):
    __tablename__ = "availability_slots"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    schedule_id: Mapped[UUID] = mapped_column(ForeignKey("doctor_schedules.id"), nullable=False)
    appointment_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    is_booked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    schedule: Mapped["DoctorSchedule"] = relationship(back_populates="availability_slots")
    appointment: Mapped["Appointment | None"] = relationship(back_populates="slot")
