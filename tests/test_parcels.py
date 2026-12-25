import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.config import get_settings
from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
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
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()
    get_settings.cache_clear()


def seed_entities(client: TestClient) -> tuple[int, int, int]:
    zone = client.post("/zones", json={"name": "Casablanca", "postal_code": "20000"})
    assert zone.status_code == 201
    sender = client.post(
        "/senders",
        json={"first_name": "Sara", "last_name": "Amrani", "email": "sara@example.com",
              "phone": "0600000000", "address": "Casablanca"},
    )
    recipient = client.post(
        "/recipients",
        json={"first_name": "Ali", "last_name": "Naji", "email": "ali@example.com",
              "phone": "0611111111", "address": "Casablanca"},
    )
    assert sender.status_code == recipient.status_code == 201
    return zone.json()["id"], sender.json()["id"], recipient.json()["id"]


def create_parcel(client: TestClient, zone_id: int, sender_id: int, recipient_id: int):
    return client.post(
        "/parcels",
        json={"description": "Documents", "weight": 0.5, "destination_city": "Casablanca",
              "sender_id": sender_id, "recipient_id": recipient_id, "zone_id": zone_id},
    )


def test_creation_tracking_history_and_delivery_proof(client: TestClient):
    zone_id, sender_id, recipient_id = seed_entities(client)
    response = create_parcel(client, zone_id, sender_id, recipient_id)
    assert response.status_code == 201
    parcel = response.json()
    assert parcel["tracking_number"].startswith("SDMS-")

    tracking = client.get(f"/tracking/{parcel['tracking_number']}")
    assert tracking.status_code == 200
    assert [entry["status"] for entry in tracking.json()["history"]] == ["created"]

    skipped_status = client.patch(
        f"/parcels/{parcel['id']}/status", json={"status": "stored"}
    )
    assert skipped_status.status_code == 422
    before_transit = client.post(
        f"/parcels/{parcel['id']}/proof",
        files={"file": ("proof.jpg", b"\xff\xd8\xffproof", "image/jpeg")},
    )
    assert before_transit.status_code == 409

    for next_status in ("collected", "stored", "in_transit"):
        update = client.patch(
            f"/parcels/{parcel['id']}/status", json={"status": next_status}
        )
        assert update.status_code == 200

    invalid_delivery = client.patch(
        f"/parcels/{parcel['id']}/status", json={"status": "delivered"}
    )
    assert invalid_delivery.status_code == 422
    invalid_file = client.post(
        f"/parcels/{parcel['id']}/proof",
        files={"file": ("proof.txt", b"not an image", "image/jpeg")},
    )
    assert invalid_file.status_code == 415
    uploaded = client.post(
        f"/parcels/{parcel['id']}/proof",
        files={"file": ("proof.jpg", b"\xff\xd8\xffproof", "image/jpeg")},
    )
    assert uploaded.status_code == 201
    proof_url = uploaded.json()["url"]
    proof = client.get(proof_url)
    assert proof.status_code == 200
    assert proof.content == b"\xff\xd8\xffproof"

    delivered = client.patch(
        f"/parcels/{parcel['id']}/status",
        json={"status": "delivered"},
    )
    assert delivered.status_code == 200
    history = client.get(f"/parcels/{parcel['id']}/history").json()
    assert [entry["status"] for entry in history] == [
        "created", "collected", "stored", "in_transit", "delivered"
    ]


def test_delivery_proof_upload_enforces_size_limit(client: TestClient, monkeypatch):
    zone_id, sender_id, recipient_id = seed_entities(client)
    parcel = create_parcel(client, zone_id, sender_id, recipient_id).json()
    for next_status in ("collected", "stored", "in_transit"):
        assert client.patch(
            f"/parcels/{parcel['id']}/status", json={"status": next_status}
        ).status_code == 200

    monkeypatch.setenv("MAX_PROOF_SIZE_BYTES", "16")
    get_settings.cache_clear()
    oversized = client.post(
        f"/parcels/{parcel['id']}/proof",
        files={"file": ("proof.jpg", b"\xff\xd8\xff" + b"x" * 20, "image/jpeg")},
    )
    assert oversized.status_code == 413


def test_assignment_rejects_courier_from_another_zone(client: TestClient):
    zone_id, sender_id, recipient_id = seed_entities(client)
    other_zone = client.post("/zones", json={"name": "Rabat", "postal_code": "10000"}).json()
    courier = client.post(
        "/couriers",
        json={"first_name": "Yassine", "last_name": "Idrissi", "phone": "0622222222",
              "vehicle": "Van", "zone_id": other_zone["id"]},
    )
    parcel = create_parcel(client, zone_id, sender_id, recipient_id).json()
    response = client.post(
        f"/parcels/{parcel['id']}/assign", json={"courier_id": courier.json()["id"]}
    )
    assert response.status_code == 422


def test_parcel_listing_filters_and_paginates(client: TestClient):
    zone_id, sender_id, recipient_id = seed_entities(client)
    assert create_parcel(client, zone_id, sender_id, recipient_id).status_code == 201
    response = client.get("/parcels?page=1&page_size=1&city=Casa&status=created")
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert len(response.json()["items"]) == 1


def test_people_can_be_updated_but_not_deleted_while_referenced(client: TestClient):
    zone_id, sender_id, recipient_id = seed_entities(client)
    assert create_parcel(client, zone_id, sender_id, recipient_id).status_code == 201
    original = {
        "first_name": "Sara",
        "last_name": "Amrani",
        "email": "sara@example.com",
        "phone": "0600000000",
        "address": "Casablanca",
    }
    original.update(address="Rabat")
    updated = client.put(f"/senders/{sender_id}", json=original)
    assert updated.status_code == 200
    assert updated.json()["address"] == "Rabat"
    assert client.delete(f"/senders/{sender_id}").status_code == 409


def test_parcel_update_keeps_assigned_courier_in_the_same_zone(client: TestClient):
    zone_id, sender_id, recipient_id = seed_entities(client)
    other_zone = client.post("/zones", json={"name": "Rabat", "postal_code": "10000"}).json()
    courier = client.post(
        "/couriers",
        json={"first_name": "Yassine", "last_name": "Idrissi", "phone": "0622222222",
              "vehicle": "Van", "zone_id": zone_id},
    ).json()
    parcel = create_parcel(client, zone_id, sender_id, recipient_id).json()
    assert client.post(
        f"/parcels/{parcel['id']}/assign", json={"courier_id": courier["id"]}
    ).status_code == 200

    updated = client.put(
        f"/parcels/{parcel['id']}",
        json={"description": "Documents", "weight": 0.5, "destination_city": "Rabat",
              "sender_id": sender_id, "recipient_id": recipient_id, "zone_id": other_zone["id"]},
    )
    assert updated.status_code == 422


def test_sender_and_courier_can_filter_their_parcels(client: TestClient):
    zone_id, sender_id, recipient_id = seed_entities(client)
    courier = client.post(
        "/couriers",
        json={"first_name": "Yassine", "last_name": "Idrissi", "phone": "0622222222",
              "vehicle": "Van", "zone_id": zone_id},
    ).json()
    parcel = create_parcel(client, zone_id, sender_id, recipient_id).json()
    assert client.post(
        f"/parcels/{parcel['id']}/assign", json={"courier_id": courier["id"]}
    ).status_code == 200

    sender_parcels = client.get(f"/senders/{sender_id}/parcels?status=created&page_size=1")
    courier_parcels = client.get(f"/couriers/{courier['id']}/parcels?status=created")
    assert sender_parcels.status_code == courier_parcels.status_code == 200
    assert sender_parcels.json()["items"][0]["id"] == parcel["id"]
    assert courier_parcels.json()["items"][0]["id"] == parcel["id"]
    assert len(client.get("/senders?search=sara@example.com").json()) == 1
    assert len(client.get("/couriers?search=van").json()) == 1
    assert client.get("/couriers/999/parcels").status_code == 404


def test_courier_cannot_change_zone_away_from_assigned_parcels(client: TestClient):
    zone_id, sender_id, recipient_id = seed_entities(client)
    other_zone = client.post("/zones", json={"name": "Rabat", "postal_code": "10000"}).json()
    courier = client.post(
        "/couriers",
        json={"first_name": "Yassine", "last_name": "Idrissi", "phone": "0622222222",
              "vehicle": "Van", "zone_id": zone_id},
    ).json()
    parcel = create_parcel(client, zone_id, sender_id, recipient_id).json()
    assert client.post(
        f"/parcels/{parcel['id']}/assign", json={"courier_id": courier["id"]}
    ).status_code == 200

    updated = client.put(
        f"/couriers/{courier['id']}",
        json={"first_name": "Yassine", "last_name": "Idrissi", "phone": "0622222222",
              "vehicle": "Van", "zone_id": other_zone["id"]},
    )
    assert updated.status_code == 409
