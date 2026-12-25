from app.models import Courier, Recipient, Sender
from app.modules.people.schemas import CourierRead, RecipientRead, SenderRead


def sender_to_read(sender: Sender) -> SenderRead:
    return SenderRead(
        id=sender.id,
        first_name=sender.first_name,
        last_name=sender.last_name,
        email=sender.email,
        phone=sender.phone,
        address=sender.address,
    )


def recipient_to_read(recipient: Recipient) -> RecipientRead:
    return RecipientRead(
        id=recipient.id,
        first_name=recipient.first_name,
        last_name=recipient.last_name,
        email=recipient.email,
        phone=recipient.phone,
        address=recipient.address,
    )


def courier_to_read(courier: Courier) -> CourierRead:
    return CourierRead(
        id=courier.id,
        first_name=courier.first_name,
        last_name=courier.last_name,
        phone=courier.phone,
        vehicle=courier.vehicle,
        zone_id=courier.zone_id,
    )
