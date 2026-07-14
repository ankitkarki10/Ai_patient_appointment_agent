from datetime import date, datetime, time
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str | None = None


class DepartmentResponse(BaseModel):
    id: UUID
    name: str
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)


class DoctorCreate(BaseModel):
    user_id: UUID
    department_id: UUID
    license_number: str = Field(min_length=2, max_length=100)
    specialization: str = Field(min_length=2, max_length=150)
    experience_years: int = Field(ge=0)
    consultation_fee: int = Field(ge=0)


class DoctorResponse(BaseModel):
    id: UUID
    user_id: UUID
    department_id: UUID
    license_number: str
    specialization: str
    experience_years: int
    consultation_fee: int

    model_config = ConfigDict(from_attributes=True)


class PatientCreate(BaseModel):
    user_id: UUID
    date_of_birth: date | None = None
    gender: str | None = None
    blood_group: str | None = None
    address: str | None = None
    emergency_contact: str | None = None


class PatientResponse(BaseModel):
    id: UUID
    user_id: UUID
    date_of_birth: date | None = None
    gender: str | None = None
    blood_group: str | None = None
    address: str | None = None
    emergency_contact: str | None = None

    model_config = ConfigDict(from_attributes=True)


class DoctorScheduleCreate(BaseModel):
    doctor_id: UUID
    day_of_week: str
    start_time: time
    end_time: time


class DoctorScheduleResponse(BaseModel):
    id: UUID
    doctor_id: UUID
    day_of_week: str
    start_time: time
    end_time: time

    model_config = ConfigDict(from_attributes=True)


class AvailabilitySlotCreate(BaseModel):
    schedule_id: UUID
    appointment_date: date
    start_time: time
    end_time: time


class AvailabilitySlotResponse(BaseModel):
    id: UUID
    schedule_id: UUID
    appointment_date: date
    start_time: time
    end_time: time
    is_booked: bool

    model_config = ConfigDict(from_attributes=True)


class AppointmentCreate(BaseModel):
    patient_id: UUID
    doctor_id: UUID
    slot_id: UUID
    reason: str = Field(min_length=2, max_length=500)


class AppointmentResponse(BaseModel):
    id: UUID
    patient_id: UUID
    doctor_id: UUID
    slot_id: UUID | None
    reason: str
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
