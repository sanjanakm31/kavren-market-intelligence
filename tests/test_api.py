from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models import User, UserSession
from app.services.ingestion.pipeline import ingest_records


def register(client):
    response = client.post("/api/v1/auth/signup", json={
        "full_name": "Test User",
        "email": "test.user@example.com",
        "password": "correct-horse-battery",
    })
    assert response.status_code == 201
    return response


def test_health_and_dashboard_api(client):
    test_client, factory = client
    assert test_client.get("/health/live").status_code == 200
    register(test_client)
    with factory() as db:
        ingest_records(db, [{
            "date": "2026-12-01", "state": "Karnataka", "district": "Bengaluru Urban",
            "market": "Bengaluru", "commodity": "Tomato", "min_price": 1800,
            "max_price": 2400, "modal_price": 2100, "arrival_tonnes": 34,
        }], source="test")
    assert test_client.get("/api/v1/meta/filters").json()["commodities"] == ["Tomato"]
    response = test_client.get("/api/v1/dashboard/summary?state=Karnataka&commodity=Tomato")
    assert response.status_code == 200
    assert response.json()["average_modal_price"] == 2100


def test_csv_upload_endpoint(client):
    test_client, factory = client
    register(test_client)
    content = b"date,state,district,market,commodity,min_price,max_price,modal_price\n2026-12-01,Karnataka,Bengaluru Urban,Bengaluru,Tomato,1800,2400,2100\n"
    response = test_client.post("/api/v1/ingestion/csv", files={"file": ("prices.csv", content, "text/csv")})
    assert response.status_code == 201
    assert response.json()["rows_inserted"] == 1


def test_optional_data_gov_connector_does_not_fake_live_data_when_disabled(client):
    test_client, factory = client
    register(test_client)
    response = test_client.post("/api/v1/ingestion/data-gov-in?state=Karnataka")
    assert response.status_code == 503
    assert "disabled" in response.json()["detail"].lower()


def test_private_apis_require_a_session(client):
    test_client, factory = client
    response = test_client.get("/api/v1/meta/filters")
    assert response.status_code == 401


def test_signup_login_me_logout_and_duplicate_email(client):
    test_client, factory = client
    created = register(test_client)
    assert "test.user@example.com" == created.json()["user"]["email"]
    assert "httponly" in created.headers.get("set-cookie", "").lower()
    assert "samesite=lax" in created.headers.get("set-cookie", "").lower()
    raw_session_token = created.cookies.get("kavren_session")
    assert raw_session_token
    with factory() as db:
        user = db.scalar(select(User).where(User.email == "test.user@example.com"))
        session_row = db.scalar(select(UserSession).where(UserSession.user_id == user.id))
        assert user.password_hash != "correct-horse-battery"
        assert user.password_hash.startswith("pbkdf2_sha256$")
        assert session_row.token_hash != raw_session_token
        assert len(session_row.token_hash) == 64

    me = test_client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["full_name"] == "Test User"

    # A second browser context can use the same persistent database-backed account session.
    from fastapi.testclient import TestClient
    with TestClient(test_client.app) as second_browser:
        second_browser.cookies.set("kavren_session", raw_session_token)
        assert second_browser.get("/api/v1/auth/me").status_code == 200

    duplicate = test_client.post("/api/v1/auth/signup", json={
        "full_name": "Duplicate", "email": "TEST.USER@example.com", "password": "another-good-password",
    })
    assert duplicate.status_code == 409

    logout = test_client.post("/api/v1/auth/logout")
    assert logout.status_code == 204
    assert test_client.get("/api/v1/auth/me").status_code == 401

    login = test_client.post("/api/v1/auth/login", json={
        "email": "TEST.USER@example.com", "password": "correct-horse-battery",
    })
    assert login.status_code == 200
    assert login.json()["user"]["email"] == "test.user@example.com"
    assert test_client.get("/api/v1/auth/me").status_code == 200


def test_signup_validation_and_bad_credentials(client):
    test_client, factory = client
    too_short = test_client.post("/api/v1/auth/signup", json={
        "full_name": "A", "email": "not-an-email", "password": "short",
    })
    assert too_short.status_code == 422
    register(test_client)
    bad_login = test_client.post("/api/v1/auth/login", json={
        "email": "test.user@example.com", "password": "wrong-password-long-enough",
    })
    assert bad_login.status_code == 401


def test_expired_session_is_rejected_and_revoked(client):
    test_client, factory = client
    created = register(test_client)
    with factory() as db:
        session_row = db.scalar(select(UserSession))
        session_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    assert test_client.get("/api/v1/auth/me").status_code == 401
    with factory() as db:
        session_row = db.scalar(select(UserSession))
        assert session_row.revoked_at is not None
