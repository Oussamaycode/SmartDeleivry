from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.zones import repository
from app.modules.zones.mapper import zone_to_read
from app.modules.zones.schemas import ZoneCreate, ZoneRead

router = APIRouter(prefix="/zones", tags=["Zones"])


@router.post("", response_model=ZoneRead, status_code=status.HTTP_201_CREATED)
def create_zone(data: ZoneCreate, db: Session = Depends(get_db)):
    try:
        zone = repository.create_zone(db, data)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A zone with this name already exists") from exc
    return zone_to_read(zone)


@router.get("", response_model=list[ZoneRead])
def list_zones(db: Session = Depends(get_db)):
    return [zone_to_read(zone) for zone in repository.list_zones(db)]


@router.get("/{zone_id}", response_model=ZoneRead)
def get_zone(zone_id: int, db: Session = Depends(get_db)):
    zone = repository.get_zone(db, zone_id)
    if zone is None:
        raise HTTPException(status_code=404, detail="Zone not found")
    return zone_to_read(zone)


@router.put("/{zone_id}", response_model=ZoneRead)
def update_zone(zone_id: int, data: ZoneCreate, db: Session = Depends(get_db)):
    zone = repository.get_zone(db, zone_id)
    if zone is None:
        raise HTTPException(status_code=404, detail="Zone not found")
    try:
        zone = repository.update_zone(db, zone, data)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A zone with this name already exists") from exc
    return zone_to_read(zone)


@router.delete("/{zone_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_zone(zone_id: int, db: Session = Depends(get_db)):
    zone = repository.get_zone(db, zone_id)
    if zone is None:
        raise HTTPException(status_code=404, detail="Zone not found")
    try:
        repository.delete_zone(db, zone)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Zone is still referenced by couriers or parcels") from exc
