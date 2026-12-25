from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    Courier,
    DeliveryHistory,
    Parcel,
    ParcelStatus,
    Priority,
)
from app.modules.parcels.schemas import ParcelCreate


def get_entity(db: Session, model: type, entity_id: int):
    return db.get(model, entity_id)


def get_parcel(db: Session, parcel_id: int) -> Parcel | None:
    return db.get(Parcel, parcel_id)


def get_courier(db: Session, courier_id: int) -> Courier | None:
    return db.get(Courier, courier_id)


def create_parcel(db: Session, data: ParcelCreate) -> Parcel:
    parcel = Parcel(**data.model_dump())
    db.add(parcel)
    db.flush()
    db.add(
        DeliveryHistory(
            parcel=parcel,
            status=ParcelStatus.CREATED,
            comment="Parcel created",
        )
    )
    db.commit()
    db.refresh(parcel)
    return parcel


def update_parcel(db: Session, parcel: Parcel, data: ParcelCreate) -> Parcel:
    for field, value in data.model_dump().items():
        setattr(parcel, field, value)
    db.commit()
    db.refresh(parcel)
    return parcel


def delete_parcel(db: Session, parcel: Parcel) -> None:
    db.delete(parcel)
    db.commit()


def assign_parcel(db: Session, parcel: Parcel, courier_id: int) -> Parcel:
    parcel.courier_id = courier_id
    db.commit()
    db.refresh(parcel)
    return parcel


def update_status(
    db: Session, parcel: Parcel, status: ParcelStatus, comment: str | None
) -> Parcel:
    parcel.status = status
    db.add(DeliveryHistory(parcel=parcel, status=status, comment=comment))
    db.commit()
    db.refresh(parcel)
    return parcel


def save_delivery_proof(db: Session, parcel: Parcel, proof_path: str) -> None:
    parcel.delivery_proof_path = proof_path
    db.commit()


def parcel_history(db: Session, parcel_id: int) -> list[DeliveryHistory]:
    return list(
        db.scalars(
            select(DeliveryHistory)
            .where(DeliveryHistory.parcel_id == parcel_id)
            .order_by(DeliveryHistory.changed_at, DeliveryHistory.id)
        )
    )


def list_parcels(
    db: Session,
    page: int,
    page_size: int,
    status_filter: ParcelStatus | None,
    zone_id: int | None,
    city: str | None,
    priority: Priority | None,
    search: str | None,
    sort_by: str,
    sort_order: str,
) -> tuple[list[Parcel], int]:
    statement = select(Parcel)
    filters = []
    if status_filter is not None:
        filters.append(Parcel.status == status_filter)
    if zone_id is not None:
        filters.append(Parcel.zone_id == zone_id)
    if city:
        filters.append(Parcel.destination_city.ilike(f"%{city}%"))
    if priority is not None:
        filters.append(Parcel.priority == priority)
    if search:
        term = f"%{search}%"
        filters.append(
            or_(Parcel.tracking_number.ilike(term), Parcel.description.ilike(term))
        )
    if filters:
        statement = statement.where(*filters)
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    order_column = getattr(Parcel, sort_by)
    statement = statement.order_by(
        order_column.asc() if sort_order == "asc" else order_column.desc()
    ).offset((page - 1) * page_size).limit(page_size)
    return list(db.scalars(statement)), total


def _list_related_parcels(
    db: Session,
    statement,
    page: int,
    page_size: int,
    status_filter: ParcelStatus | None,
) -> tuple[list[Parcel], int]:
    if status_filter is not None:
        statement = statement.where(Parcel.status == status_filter)
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    statement = (
        statement.order_by(Parcel.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(db.scalars(statement)), total


def list_sender_parcels(
    db: Session,
    sender_id: int,
    page: int,
    page_size: int,
    status_filter: ParcelStatus | None,
) -> tuple[list[Parcel], int]:
    return _list_related_parcels(
        db,
        select(Parcel).where(Parcel.sender_id == sender_id),
        page,
        page_size,
        status_filter,
    )


def list_courier_parcels(
    db: Session,
    courier_id: int,
    page: int,
    page_size: int,
    status_filter: ParcelStatus | None,
) -> tuple[list[Parcel], int]:
    return _list_related_parcels(
        db,
        select(Parcel).where(Parcel.courier_id == courier_id),
        page,
        page_size,
        status_filter,
    )


def get_parcel_by_tracking(db: Session, tracking_number: str) -> Parcel | None:
    return db.scalar(
        select(Parcel).where(Parcel.tracking_number == tracking_number)
    )
