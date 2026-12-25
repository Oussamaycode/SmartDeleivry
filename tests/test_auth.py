import bcrypt
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.main import app
from app.models import Sender, Utilisateur


@pytest.fixture
def auth_client(monkeypatch):
    monkeypatch.setenv(
        "JWT_SECRET_KEY", "0123456789abcdef0123456789abcdef"
    )
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    get_settings.cache_clear()

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, expire_on_commit=False)
    Base.metadata.create_all(engine)

    def override_get_db():
        with TestingSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client, TestingSession

    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()
    get_settings.cache_clear()


def register_payload() -> dict:
    return {
        "first_name": "Sara",
        "last_name": "Amrani",
        "email": "sara@example.com",
        "password": "strong-password",
        "phone": "0600000000",
        "address": "Casablanca",
    }


def test_register_login_and_me(auth_client):
    client, TestingSession = auth_client
    register_response = client.post("/auth/register", json=register_payload())

    assert register_response.status_code == 201
    token = register_response.json()["access_token"]
    claims = jwt.decode(
        token,
        "0123456789abcdef0123456789abcdef",
        algorithms=["HS256"],
    )
    assert claims["sub"] == "1"
    assert claims["role"] == "client_expediteur"
    assert "exp" in claims

    with TestingSession() as db:
        user = db.scalar(
            select(Utilisateur).where(Utilisateur.email == "sara@example.com")
        )
        assert user is not None
        assert user.role.value == "client_expediteur"
        assert bcrypt.checkpw(
            b"strong-password", user.password_hash.encode("utf-8")
        )
        sender = db.get(Sender, user.sender_id)
        assert sender is not None
        assert sender.email == "sara@example.com"

    login_response = client.post(
        "/auth/login",
        json={"email": "sara@example.com", "password": "strong-password"},
    )
    assert login_response.status_code == 200

    me_response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {login_response.json()['access_token']}"},
    )
    assert me_response.status_code == 200
    assert me_response.json()["email"] == "sara@example.com"
    assert me_response.json()["role"] == "client_expediteur"
    assert me_response.json()["sender_id"] == 1
    assert me_response.json()["courier_id"] is None


def test_register_duplicate_and_invalid_login(auth_client):
    client, _ = auth_client
    assert client.post("/auth/register", json=register_payload()).status_code == 201
    assert client.post("/auth/register", json=register_payload()).status_code == 409

    invalid_login = client.post(
        "/auth/login",
        json={"email": "sara@example.com", "password": "wrong-password"},
    )
    assert invalid_login.status_code == 401
