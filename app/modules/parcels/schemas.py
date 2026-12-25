from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import ParcelStatus, Priority


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ParcelCreate(BaseModel):
    description: str = Field(min_length=1)
    weight: float = Field(gt=0)
    priority: Priority = Priority.NORMAL
    destination_city: str = Field(min_length=1, max_length=120)
    sender_id: int = Field(gt=0)
    recipient_id: int = Field(gt=0)
    zone_id: int = Field(gt=0)


class ParcelRead(ORMModel):
    id: int
    tracking_number: str
    description: str
    weight: float
    status: ParcelStatus
    priority: Priority
    destination_city: str
    courier_id: int | None
    sender_id: int
    recipient_id: int
    zone_id: int
    created_at: datetime


class ParcelPage(BaseModel):
    items: list[ParcelRead]
    total: int
    page: int
    page_size: int


class ParcelAssignment(BaseModel):
    courier_id: int = Field(gt=0)


class StatusUpdate(BaseModel):
    status: ParcelStatus
    comment: str | None = None


class ProofUploadRead(BaseModel):
    url: str


class HistoryRead(ORMModel):
    id: int
    parcel_id: int
    status: ParcelStatus
    changed_at: datetime
    comment: str | None


class TrackingRead(ParcelRead):
    history: list[HistoryRead]
