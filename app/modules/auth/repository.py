from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Sender, Utilisateur


def get_user_by_email(db: Session, email: str) -> Utilisateur | None:
    return db.scalar(select(Utilisateur).where(Utilisateur.email == email))


def create_client_user(
    db: Session,
    sender_data: dict,
    email: str,
    password_hash: str,
) -> Utilisateur:
    sender = Sender(**sender_data)
    db.add(sender)
    db.flush()

    user = Utilisateur(
        email=email,
        password_hash=password_hash,
        role="client_expediteur",
        sender_id=sender.id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
