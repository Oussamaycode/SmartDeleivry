from app.models import DeliveryHistory, Parcel
from app.modules.parcels.schemas import (
    HistoryRead,
    ParcelPage,
    ParcelRead,
    TrackingRead,
)


def parcel_to_read(parcel: Parcel) -> ParcelRead:
    return ParcelRead(
        id=parcel.id,
        tracking_number=parcel.tracking_number,
        description=parcel.description,
        weight=parcel.weight,
        status=parcel.status,
        priority=parcel.priority,
        destination_city=parcel.destination_city,
        courier_id=parcel.courier_id,
        sender_id=parcel.sender_id,
        recipient_id=parcel.recipient_id,
        zone_id=parcel.zone_id,
        created_at=parcel.created_at,
    )


def history_to_read(history: DeliveryHistory) -> HistoryRead:
    return HistoryRead(
        id=history.id,
        parcel_id=history.parcel_id,
        status=history.status,
        changed_at=history.changed_at,
        comment=history.comment,
    )


def tracking_to_read(parcel: Parcel, history: list[DeliveryHistory]) -> TrackingRead:
    parcel_data = parcel_to_read(parcel).model_dump()
    return TrackingRead(**parcel_data, history=[history_to_read(entry) for entry in history])


def parcel_page_to_read(
    parcels: list[Parcel], total: int, page: int, page_size: int
) -> ParcelPage:
    return ParcelPage(
        items=[parcel_to_read(parcel) for parcel in parcels],
        total=total,
        page=page,
        page_size=page_size,
    )
