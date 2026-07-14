from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MedicalRecordCreate(BaseModel):
    appointment_id: UUID
    diagnosis: str | None = None
    notes: str | None = None


class MedicalRecordResponse(BaseModel):
    id: UUID
    appointment_id: UUID
    diagnosis: str | None = None
    notes: str | None = None

    model_config = ConfigDict(from_attributes=True)


class PrescriptionCreate(BaseModel):
    medical_record_id: UUID
    medicine: str = Field(min_length=1, max_length=200)
    dosage: str = Field(min_length=1, max_length=100)
    duration: str = Field(min_length=1, max_length=100)


class PrescriptionResponse(BaseModel):
    id: UUID
    medical_record_id: UUID
    medicine: str
    dosage: str
    duration: str

    model_config = ConfigDict(from_attributes=True)


class ConversationCreate(BaseModel):
    patient_id: UUID
    message: str = Field(min_length=1, max_length=2000)
    role: str = Field(min_length=1, max_length=20)


class ConversationResponse(BaseModel):
    id: UUID
    patient_id: UUID
    message: str
    role: str
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)


class AuditLogResponse(BaseModel):
    id: UUID
    user_id: UUID | None = None
    action: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
