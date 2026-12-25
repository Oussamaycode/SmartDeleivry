import logging
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.proof_storage import (
    InvalidProofError,
    ProofTooLargeError,
    delete_delivery_proof,
    resolve_delivery_proof,
    store_delivery_proof,
)
from app.models import Courier, ParcelStatus, Priority, Recipient, Sender, Zone
from app.modules.parcels import repository
from app.modules.parcels.mapper import (
    history_to_read,
    parcel_page_to_read,
    parcel_to_read,
    tracking_to_read,
)
from app.modules.parcels.schemas import (
    HistoryRead,
    ParcelAssignment,
    ParcelCreate,
    ParcelPage,
    ParcelRead,
    ProofUploadRead,
    StatusUpdate,
    TrackingRead,
)
from app.modules.parcels.services import (
    assign_parcel,
    create_parcel,
    parcel_history,
    update_parcel_status,
)

router = APIRouter(tags=["Colis"])
logger = logging.getLogger(__name__)


@router.post("/parcels", response_model=ParcelRead, status_code=status.HTTP_201_CREATED)
def post_parcel(data: ParcelCreate, db: Session = Depends(get_db)):
    try:
        return parcel_to_read(create_parcel(db, data))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/parcels", response_model=ParcelPage)
def list_parcels(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: ParcelStatus | None = Query(None, alias="status"),
    zone_id: int | None = Query(None, gt=0),
    city: str | None = None,
    priority: Priority | None = None,
    search: str | None = Query(None, min_length=1, max_length=120),
    sort_by: str = Query("created_at", pattern="^(created_at|tracking_number|priority|destination_city)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
):
    parcels, total = repository.list_parcels(
        db,
        page,
        page_size,
        status_filter,
        zone_id,
        city,
        priority,
        search,
        sort_by,
        sort_order,
    )
    return parcel_page_to_read(parcels, total, page, page_size)


@router.get("/senders/{sender_id}/parcels", response_model=ParcelPage)
def list_sender_parcels(
    sender_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: ParcelStatus | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
):
    if repository.get_entity(db, Sender, sender_id) is None:
        raise HTTPException(status_code=404, detail="Sender not found")
    parcels, total = repository.list_sender_parcels(
        db, sender_id, page, page_size, status_filter
    )
    return parcel_page_to_read(parcels, total, page, page_size)


@router.get("/couriers/{courier_id}/parcels", response_model=ParcelPage)
def list_courier_parcels(
    courier_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: ParcelStatus | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
):
    if repository.get_entity(db, Courier, courier_id) is None:
        raise HTTPException(status_code=404, detail="Courier not found")
    parcels, total = repository.list_courier_parcels(
        db, courier_id, page, page_size, status_filter
    )
    return parcel_page_to_read(parcels, total, page, page_size)


@router.get("/parcels/{parcel_id}", response_model=ParcelRead)
def get_parcel(parcel_id: int, db: Session = Depends(get_db)):
    parcel = repository.get_parcel(db, parcel_id)
    if parcel is None:
        raise HTTPException(status_code=404, detail="Parcel not found")
    return parcel_to_read(parcel)


@router.put("/parcels/{parcel_id}", response_model=ParcelRead)
def put_parcel(parcel_id: int, data: ParcelCreate, db: Session = Depends(get_db)):
    parcel = repository.get_parcel(db, parcel_id)
    if parcel is None:
        raise HTTPException(status_code=404, detail="Parcel not found")
    for model, entity_id, label in (
        (Sender, data.sender_id, "Sender"),
        (Recipient, data.recipient_id, "Recipient"),
        (Zone, data.zone_id, "Zone"),
    ):
        if repository.get_entity(db, model, entity_id) is None:
            raise HTTPException(status_code=404, detail=f"{label} not found")
    if parcel.courier_id is not None:
        courier = repository.get_entity(db, Courier, parcel.courier_id)
        if courier is not None and courier.zone_id != data.zone_id:
            raise HTTPException(status_code=422, detail="Assigned courier and parcel must belong to the same zone")
    try:
        parcel = repository.update_parcel(db, parcel, data)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Could not update parcel") from exc
    return parcel_to_read(parcel)


@router.delete("/parcels/{parcel_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_parcel(parcel_id: int, db: Session = Depends(get_db)):
    parcel = repository.get_parcel(db, parcel_id)
    if parcel is None:
        raise HTTPException(status_code=404, detail="Parcel not found")
    proof_path = parcel.delivery_proof_path
    repository.delete_parcel(db, parcel)
    if proof_path:
        delete_delivery_proof(proof_path, get_settings())


@router.post("/parcels/{parcel_id}/assign", response_model=ParcelRead)
def post_assignment(parcel_id: int, data: ParcelAssignment, db: Session = Depends(get_db)):
    parcel = repository.get_parcel(db, parcel_id)
    if parcel is None:
        raise HTTPException(status_code=404, detail="Parcel not found")
    try:
        return parcel_to_read(assign_parcel(db, parcel, data.courier_id))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post(
    "/parcels/{parcel_id}/proof",
    response_model=ProofUploadRead,
    status_code=status.HTTP_201_CREATED,
)
def upload_parcel_proof(
    parcel_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    parcel = repository.get_parcel(db, parcel_id)
    if parcel is None:
        raise HTTPException(status_code=404, detail="Parcel not found")
    if parcel.status != ParcelStatus.IN_TRANSIT:
        raise HTTPException(status_code=409, detail="Proof can only be uploaded for an in-transit parcel")
    if parcel.delivery_proof_path:
        raise HTTPException(status_code=409, detail="A delivery proof has already been uploaded")

    settings = get_settings()
    try:
        proof_path = store_delivery_proof(file.file, settings)
    except InvalidProofError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except ProofTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    finally:
        file.file.close()

    try:
        repository.save_delivery_proof(db, parcel, proof_path)
    except SQLAlchemyError:
        db.rollback()
        delete_delivery_proof(proof_path, settings)
        logger.exception("Could not save uploaded proof for parcel %s", parcel_id)
        raise

    return ProofUploadRead(url=f"/delivery-proofs/{proof_path.rsplit('/', 1)[-1]}")


@router.get("/delivery-proofs/{filename}")
def get_delivery_proof(filename: str):
    settings = get_settings()
    proof_path = resolve_delivery_proof(f"proofs/{filename}", settings)
    if proof_path is None:
        raise HTTPException(status_code=404, detail="Delivery proof not found")
    media_types = {".jpg": "image/jpeg", ".png": "image/png", ".pdf": "application/pdf"}
    return FileResponse(
        proof_path,
        media_type=media_types[proof_path.suffix],
        filename=proof_path.name,
        content_disposition_type="attachment",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.patch("/parcels/{parcel_id}/status", response_model=ParcelRead)
def patch_parcel_status(parcel_id: int, data: StatusUpdate, db: Session = Depends(get_db)):
    parcel = repository.get_parcel(db, parcel_id)
    if parcel is None:
        raise HTTPException(status_code=404, detail="Parcel not found")
    try:
        return parcel_to_read(update_parcel_status(db, parcel, data))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/tracking/{tracking_number}", response_model=TrackingRead)
def track_parcel(tracking_number: str, db: Session = Depends(get_db)):
    parcel = repository.get_parcel_by_tracking(db, tracking_number)
    if parcel is None:
        raise HTTPException(status_code=404, detail="Tracking number not found")
    return tracking_to_read(parcel, parcel_history(db, parcel.id))


@router.get("/parcels/{parcel_id}/history", response_model=list[HistoryRead])
def get_history(parcel_id: int, db: Session = Depends(get_db)):
    if repository.get_parcel(db, parcel_id) is None:
        raise HTTPException(status_code=404, detail="Parcel not found")
    return [history_to_read(entry) for entry in parcel_history(db, parcel_id)]
