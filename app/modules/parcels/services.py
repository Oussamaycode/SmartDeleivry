from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.proof_storage import resolve_delivery_proof
from app.models import (
    DeliveryHistory,
    Parcel,
    ParcelStatus,
    Recipient,
    Sender,
    Zone,
)
from app.modules.parcels import repository
from app.modules.parcels.schemas import ParcelCreate, StatusUpdate


NEXT_STATUS = {
    ParcelStatus.CREATED: ParcelStatus.COLLECTED,
    ParcelStatus.COLLECTED: ParcelStatus.STORED,
    ParcelStatus.STORED: ParcelStatus.IN_TRANSIT,
    ParcelStatus.IN_TRANSIT: ParcelStatus.DELIVERED,
}


def create_parcel(db: Session, data: ParcelCreate) -> Parcel:
    for model, entity_id, label in (
        (Sender, data.sender_id, "Sender"),
        (Recipient, data.recipient_id, "Recipient"),
        (Zone, data.zone_id, "Zone"),
    ):
        if repository.get_entity(db, model, entity_id) is None:
            raise LookupError(f"{label} not found")
    return repository.create_parcel(db, data)


def assign_parcel(db: Session, parcel: Parcel, courier_id: int) -> Parcel:
    courier = repository.get_courier(db, courier_id)
    if courier is None:
        raise LookupError("Courier not found")
    if courier.zone_id != parcel.zone_id:
        raise ValueError("Courier and parcel must belong to the same zone")
    return repository.assign_parcel(db, parcel, courier.id)


def update_parcel_status(
    db: Session, parcel: Parcel, data: StatusUpdate
) -> Parcel:
    if data.status != parcel.status:
        expected_status = NEXT_STATUS.get(parcel.status)
        if data.status != expected_status:
            next_value = expected_status.value if expected_status else "no further status"
            raise ValueError(
                f"Invalid status transition; expected {next_value}"
            )

    if data.status == ParcelStatus.DELIVERED:
        if not parcel.delivery_proof_path or not resolve_delivery_proof(
            parcel.delivery_proof_path, get_settings()
        ):
            raise ValueError("A valid uploaded delivery proof is required")

    if data.status != parcel.status:
        return repository.update_status(db, parcel, data.status, data.comment)
    return parcel


def parcel_history(db: Session, parcel_id: int) -> list[DeliveryHistory]:
    return repository.parcel_history(db, parcel_id)
