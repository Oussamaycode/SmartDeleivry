from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Courier, Parcel, Recipient, Sender


def create_entity(db: Session, model: type[Any], data: dict[str, Any]) -> Any:
    entity = model(**data)
    db.add(entity)
    db.commit()
    db.refresh(entity)
    return entity


def get_entity(db: Session, model: type[Any], entity_id: int) -> Any | None:
    return db.get(model, entity_id)


def update_entity(
    db: Session, model: type[Any], entity_id: int, data: dict[str, Any]
) -> Any | None:
    entity = db.get(model, entity_id)
    if entity is None:
        return None
    for field, value in data.items():
        setattr(entity, field, value)
    db.commit()
    db.refresh(entity)
    return entity


def delete_entity(db: Session, model: type[Any], entity_id: int) -> bool:
    entity = db.get(model, entity_id)
    if entity is None:
        return False
    db.delete(entity)
    db.commit()
    return True


def list_senders(db: Session, search: str | None) -> list[Sender]:
    statement = select(Sender)
    if search:
        term = f"%{search}%"
        statement = statement.where(
            or_(
                Sender.first_name.ilike(term),
                Sender.last_name.ilike(term),
                Sender.email.ilike(term),
                Sender.phone.ilike(term),
            )
        )
    return list(db.scalars(statement.order_by(Sender.last_name, Sender.first_name)))


def list_recipients(db: Session, search: str | None) -> list[Recipient]:
    statement = select(Recipient)
    if search:
        term = f"%{search}%"
        statement = statement.where(
            or_(
                Recipient.first_name.ilike(term),
                Recipient.last_name.ilike(term),
                Recipient.email.ilike(term),
                Recipient.phone.ilike(term),
            )
        )
    return list(
        db.scalars(statement.order_by(Recipient.last_name, Recipient.first_name))
    )


def list_couriers(
    db: Session, zone_id: int | None, search: str | None
) -> list[Courier]:
    statement = select(Courier).order_by(Courier.last_name, Courier.first_name)
    if zone_id is not None:
        statement = statement.where(Courier.zone_id == zone_id)
    if search:
        term = f"%{search}%"
        statement = statement.where(
            or_(
                Courier.first_name.ilike(term),
                Courier.last_name.ilike(term),
                Courier.phone.ilike(term),
                Courier.vehicle.ilike(term),
            )
        )
    return list(db.scalars(statement))


def courier_has_conflicting_assignment(
    db: Session, courier_id: int, zone_id: int
) -> bool:
    conflicting_assignment = db.scalar(
        select(Parcel.id)
        .where(Parcel.courier_id == courier_id, Parcel.zone_id != zone_id)
        .limit(1)
    )
    return conflicting_assignment is not None
