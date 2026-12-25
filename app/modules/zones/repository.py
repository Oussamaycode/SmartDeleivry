from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Zone
from app.modules.zones.schemas import ZoneCreate


def create_zone(db: Session, data: ZoneCreate) -> Zone:
    zone = Zone(**data.model_dump())
    db.add(zone)
    db.commit()
    db.refresh(zone)
    return zone


def list_zones(db: Session) -> list[Zone]:
    return list(db.scalars(select(Zone).order_by(Zone.name)))


def get_zone(db: Session, zone_id: int) -> Zone | None:
    return db.get(Zone, zone_id)


def update_zone(db: Session, zone: Zone, data: ZoneCreate) -> Zone:
    for field, value in data.model_dump().items():
        setattr(zone, field, value)
    db.commit()
    db.refresh(zone)
    return zone


def delete_zone(db: Session, zone: Zone) -> None:
    db.delete(zone)
    db.commit()
