from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session


def test_health_docs_schema_and_api_redirect(client):
    assert client.get("/api/health").json() == {"ok": True}
    assert client.get("/api/docs").status_code == 200
    assert "/api/openapi.json" in client.get("/api/docs").text
    schema = client.get("/api/openapi.json").json()
    assert schema["openapi"].startswith("3.")
    assert "/api/appointments" in schema["paths"]
    response = client.get("/api", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/api/docs"


def test_appointment_requires_kg_phone_and_private_data_is_protected(client, admin_headers):
    bad = client.post("/api/appointments", json={"name": "Тест", "phone": "+74951234567"})
    assert bad.status_code == 422
    response = client.post(
        "/api/appointments",
        json={"name": "Тестовый пациент", "phone": "0555 12-34-56", "specialty": "Терапия"},
    )
    assert response.status_code == 201
    assert set(response.json()) == {"id", "status"}
    assert client.get("/api/admin/appointments").status_code == 401
    appointments = client.get("/api/admin/appointments", headers=admin_headers).json()
    assert appointments[0]["phone"] == "+996555123456"
    assert appointments[0]["specialty"] == "Терапия"
    changed = client.patch(
        f"/api/admin/appointments/{response.json()['id']}",
        headers=admin_headers,
        json={"status": "confirmed"},
    )
    assert changed.status_code == 200
    assert changed.json()["status"] == "confirmed"
    users = client.get("/api/admin/users", headers=admin_headers).json()
    assert users
    assert "password_hash" not in users[0]


def test_roles_are_enforced_by_backend(client, admin_headers):
    for role in ("registrar", "doctor"):
        created = client.post(
            "/api/admin/users",
            headers=admin_headers,
            json={
                "email": f"{role}@balance.test",
                "password": "test-staff-password-123",
                "role": role,
            },
        )
        assert created.status_code == 201
        login = client.post(
            "/api/auth/login",
            json={"email": f"{role}@balance.test", "password": "test-staff-password-123"},
        )
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        expected = 200 if role == "registrar" else 403
        assert client.get("/api/admin/appointments", headers=headers).status_code == expected
        assert client.get("/api/admin/users", headers=headers).status_code == 403
        assert client.get("/api/admin/audit", headers=headers).status_code == 403
        assert client.delete("/api/admin/appointments/1", headers=headers).status_code == 403


def test_data_and_admin_survive_application_restart(database):
    from fastapi.testclient import TestClient
    from app.main import _hits, app
    from app.models import User

    _hits.clear()
    with TestClient(app) as first:
        assert first.post(
            "/api/appointments", json={"name": "Сохранённый пациент", "phone": "+996555123456"}
        ).status_code == 201
    with Session(database) as session:
        initial_hash = session.scalar(select(User.password_hash))
    with TestClient(app) as second:
        login = second.post(
            "/api/auth/login",
            json={"email": "admin@balance.test", "password": "test-only-admin-password-123"},
        )
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        items = second.get("/api/admin/appointments", headers=headers).json()
        assert items[0]["name"] == "Сохранённый пациент"
    with Session(database) as session:
        assert session.scalar(select(User.password_hash)) == initial_hash


def test_bad_signed_identity_and_oversize_password_do_not_crash(client):
    from app.config import SECRET_KEY

    token = jwt.encode(
        {"sub": "not-a-user-id", "exp": datetime.now(timezone.utc) + timedelta(minutes=1)},
        SECRET_KEY,
        algorithm="HS256",
    )
    response = client.get(
        "/api/admin/users", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401
    assert client.post(
        "/api/auth/login", json={"email": "admin@balance.test", "password": "x" * 100}
    ).status_code == 401


def test_health_reports_database_outage(client):
    from sqlalchemy.exc import OperationalError
    from app.db import get_db
    from app.main import app

    class OfflineDatabase:
        def execute(self, _statement):
            raise OperationalError("SELECT 1", None, Exception("offline"))

    app.dependency_overrides[get_db] = lambda: OfflineDatabase()
    try:
        response = client.get("/api/health")
        assert response.status_code == 503
        assert response.json() == {"detail": "База данных недоступна"}
    finally:
        app.dependency_overrides.pop(get_db)


def test_staff_password_management_does_not_print_password(database, monkeypatch, capsys):
    from app import manage
    from app.models import User
    from app.security import verify_password

    password = "test-management-password-123"
    monkeypatch.setattr(manage, "getpass", lambda _: password)
    monkeypatch.setattr(
        "sys.argv", ["manage", "create-user", "staff@balance.test", "--role", "registrar"]
    )
    manage.main()
    assert password not in capsys.readouterr().out
    with Session(database) as session:
        user = session.scalar(select(User).where(User.email == "staff@balance.test"))
        assert verify_password(password, user.password_hash)
        assert user.role.value == "registrar"

    replacement = "test-replacement-password-456"
    monkeypatch.setattr(manage, "getpass", lambda _: replacement)
    monkeypatch.setattr("sys.argv", ["manage", "reset-password", "staff@balance.test"])
    manage.main()
    assert replacement not in capsys.readouterr().out
    with Session(database) as session:
        user = session.scalar(select(User).where(User.email == "staff@balance.test"))
        assert verify_password(replacement, user.password_hash)
        assert not verify_password(password, user.password_hash)
