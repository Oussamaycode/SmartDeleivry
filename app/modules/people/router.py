from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Courier, Recipient, Sender, Zone
from app.modules.people import repository
from app.modules.people.mapper import courier_to_read, recipient_to_read, sender_to_read
from app.modules.people.schemas import (
    CourierCreate,
    CourierRead,
    PersonCreate,
    RecipientRead,
    SenderRead,
)

router = APIRouter(tags=["Clients, destinataires et livreurs"])


def _create(db: Session, model, data: dict, conflict: str):
    try:
        return repository.create_entity(db, model, data)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=conflict) from exc


def _update(db: Session, model, entity_id: int, data: dict, not_found: str, conflict: str):
    try:
        entity = repository.update_entity(db, model, entity_id, data)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=conflict) from exc
    if entity is None:
        raise HTTPException(status_code=404, detail=not_found)
    return entity


def _delete(db: Session, model, entity_id: int, not_found: str, conflict: str):
    try:
        deleted = repository.delete_entity(db, model, entity_id)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=conflict) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail=not_found)


@router.post("/senders", response_model=SenderRead, status_code=status.HTTP_201_CREATED)
def create_sender(data: PersonCreate, db: Session = Depends(get_db)):
    return sender_to_read(
        _create(db, Sender, data.model_dump(), "Sender email already exists")
    )


@router.put("/senders/{sender_id}", response_model=SenderRead)
def update_sender(sender_id: int, data: PersonCreate, db: Session = Depends(get_db)):
    return sender_to_read(
        _update(
            db, Sender, sender_id, data.model_dump(),
            "Sender not found", "Sender email already exists",
        )
    )


@router.delete("/senders/{sender_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sender(sender_id: int, db: Session = Depends(get_db)):
    _delete(db, Sender, sender_id, "Sender not found", "Sender is still referenced by parcels")


@router.get("/senders", response_model=list[SenderRead])
def list_senders(
    search: str | None = Query(None, min_length=1, max_length=120),
    db: Session = Depends(get_db),
):
    return [
        sender_to_read(sender)
        for sender in repository.list_senders(db, search)
    ]


@router.post("/recipients", response_model=RecipientRead, status_code=status.HTTP_201_CREATED)
def create_recipient(data: PersonCreate, db: Session = Depends(get_db)):
    return recipient_to_read(
        _create(db, Recipient, data.model_dump(), "Could not create recipient")
    )


@router.put("/recipients/{recipient_id}", response_model=RecipientRead)
def update_recipient(recipient_id: int, data: PersonCreate, db: Session = Depends(get_db)):
    return recipient_to_read(
        _update(
            db, Recipient, recipient_id, data.model_dump(),
            "Recipient not found", "Could not update recipient",
        )
    )


@router.delete("/recipients/{recipient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recipient(recipient_id: int, db: Session = Depends(get_db)):
    _delete(db, Recipient, recipient_id, "Recipient not found", "Recipient is still referenced by parcels")


@router.get("/recipients", response_model=list[RecipientRead])
def list_recipients(
    search: str | None = Query(None, min_length=1, max_length=120),
    db: Session = Depends(get_db),
):
    return [
        recipient_to_read(recipient)
        for recipient in repository.list_recipients(db, search)
    ]


@router.post("/couriers", response_model=CourierRead, status_code=status.HTTP_201_CREATED)
def create_courier(data: CourierCreate, db: Session = Depends(get_db)):
    if repository.get_entity(db, Zone, data.zone_id) is None:
        raise HTTPException(status_code=404, detail="Zone not found")
    return courier_to_read(
        _create(db, Courier, data.model_dump(), "A courier with this phone already exists")
    )


@router.put("/couriers/{courier_id}", response_model=CourierRead)
def update_courier(courier_id: int, data: CourierCreate, db: Session = Depends(get_db)):
    if repository.get_entity(db, Zone, data.zone_id) is None:
        raise HTTPException(status_code=404, detail="Zone not found")
    courier = repository.get_entity(db, Courier, courier_id)
    if courier is None:
        raise HTTPException(status_code=404, detail="Courier not found")
    if repository.courier_has_conflicting_assignment(
        db, courier_id, data.zone_id
    ):
        raise HTTPException(
            status_code=409,
            detail="Courier zone cannot change while assigned parcels belong to another zone",
        )
    return courier_to_read(
        _update(
            db, Courier, courier_id, data.model_dump(), "Courier not found",
            "A courier with this phone already exists",
        )
    )


@router.delete("/couriers/{courier_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_courier(courier_id: int, db: Session = Depends(get_db)):
    _delete(db, Courier, courier_id, "Courier not found", "Could not delete courier")


@router.get("/couriers", response_model=list[CourierRead])
def list_couriers(
    zone_id: int | None = Query(None, gt=0),
    search: str | None = Query(None, min_length=1, max_length=120),
    db: Session = Depends(get_db),
):
    return [
        courier_to_read(courier)
        for courier in repository.list_couriers(db, zone_id, search)
    ]
