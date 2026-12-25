import enum
import secrets
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ParcelStatus(str, enum.Enum):
    CREATED = "created"
    COLLECTED = "collected"
    STORED = "stored"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"


class Priority(str, enum.Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class UserRole(str, enum.Enum):
    CLIENT_EXPEDITEUR = "client_expediteur"
    LIVREUR = "livreur"


class Zone(Base):
    __tablename__ = "zones"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    postal_code: Mapped[str] = mapped_column(String(12), index=True)
    couriers: Mapped[list["Courier"]] = relationship(back_populates="zone")


class Sender(Base):
    __tablename__ = "senders"

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    phone: Mapped[str] = mapped_column(String(30))
    address: Mapped[str] = mapped_column(Text)
    parcels: Mapped[list["Parcel"]] = relationship(back_populates="sender")
    utilisateur: Mapped["Utilisateur | None"] = relationship(
        back_populates="sender", uselist=False
    )


class Recipient(Base):
    __tablename__ = "recipients"

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), index=True)
    phone: Mapped[str] = mapped_column(String(30))
    address: Mapped[str] = mapped_column(Text)
    parcels: Mapped[list["Parcel"]] = relationship(back_populates="recipient")


class Courier(Base):
    __tablename__ = "couriers"

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(30), unique=True)
    vehicle: Mapped[str] = mapped_column(String(100))
    zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id", ondelete="RESTRICT"), index=True)
    zone: Mapped[Zone] = relationship(back_populates="couriers")
    parcels: Mapped[list["Parcel"]] = relationship(back_populates="courier")
    utilisateur: Mapped["Utilisateur | None"] = relationship(
        back_populates="courier", uselist=False
    )


class Utilisateur(Base):
    __tablename__ = "utilisateurs"
    __table_args__ = (
        CheckConstraint(
            "(role = 'client_expediteur' AND sender_id IS NOT NULL "
            "AND courier_id IS NULL) OR "
            "(role = 'livreur' AND courier_id IS NOT NULL "
            "AND sender_id IS NULL)",
            name="ck_utilisateurs_role_profile",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(
        Enum(
            UserRole,
            native_enum=False,
            values_callable=lambda role: [member.value for member in role],
        ),
        index=True,
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True
    )
    sender_id: Mapped[int | None] = mapped_column(
        ForeignKey("senders.id", ondelete="RESTRICT"), unique=True, nullable=True
    )
    courier_id: Mapped[int | None] = mapped_column(
        ForeignKey("couriers.id", ondelete="RESTRICT"), unique=True, nullable=True
    )

    sender: Mapped[Sender | None] = relationship(back_populates="utilisateur")
    courier: Mapped[Courier | None] = relationship(back_populates="utilisateur")


class Parcel(Base):
    __tablename__ = "parcels"

    id: Mapped[int] = mapped_column(primary_key=True)
    tracking_number: Mapped[str] = mapped_column(
        String(32), unique=True, index=True,
        default=lambda: f"SDMS-{secrets.token_hex(6).upper()}",
    )
    description: Mapped[str] = mapped_column(Text)
    weight: Mapped[float] = mapped_column(Float)
    status: Mapped[ParcelStatus] = mapped_column(
        Enum(ParcelStatus, native_enum=False), default=ParcelStatus.CREATED, index=True
    )
    priority: Mapped[Priority] = mapped_column(
        Enum(Priority, native_enum=False), default=Priority.NORMAL, index=True
    )
    destination_city: Mapped[str] = mapped_column(String(120), index=True)
    courier_id: Mapped[int | None] = mapped_column(
        ForeignKey("couriers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    sender_id: Mapped[int] = mapped_column(ForeignKey("senders.id", ondelete="RESTRICT"), index=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("recipients.id", ondelete="RESTRICT"), index=True)
    zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id", ondelete="RESTRICT"), index=True)
    delivery_proof_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)

    courier: Mapped[Courier | None] = relationship(back_populates="parcels")
    sender: Mapped[Sender] = relationship(back_populates="parcels")
    recipient: Mapped[Recipient] = relationship(back_populates="parcels")
    history: Mapped[list["DeliveryHistory"]] = relationship(
        back_populates="parcel", cascade="all, delete-orphan", order_by="DeliveryHistory.changed_at"
    )


class DeliveryHistory(Base):
    __tablename__ = "delivery_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    parcel_id: Mapped[int] = mapped_column(ForeignKey("parcels.id", ondelete="CASCADE"), index=True)
    status: Mapped[ParcelStatus] = mapped_column(Enum(ParcelStatus, native_enum=False))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    parcel: Mapped[Parcel] = relationship(back_populates="history")
