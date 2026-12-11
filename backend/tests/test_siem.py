import json

import pytest

PASSWORD = "Very-Secret-Pass-987654321"


@pytest.fixture
def siem_file(tmp_path):
    from app import siem

    path = tmp_path / "backend.json"
    siem.configure(str(path))
    yield path
    siem.configure(None)


def events(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_failed_login_is_logged_without_password(client, siem_file):
    response = client.post("/api/auth/login",
                           json={"email": "attacker@evil.test", "password": PASSWORD})
    assert response.status_code == 401
    text = siem_file.read_text(encoding="utf-8")
    assert PASSWORD not in text
    [record] = [e for e in events(siem_file) if e["event"] == "auth_failure"]
    assert record["app"] == "clinic"
    assert record["user_id"] == "attacker@evil.test"
    assert record["client_ip"]


def test_successful_login_and_token_not_logged(client, siem_file, admin_headers):
    token = admin_headers["Authorization"].split()[1]
    assert token not in siem_file.read_text(encoding="utf-8")
    assert any(e["event"] == "login_success" for e in events(siem_file))


def test_invalid_and_missing_token(client, siem_file):
    assert client.get("/api/admin/users").status_code == 401
    assert client.get("/api/admin/users",
                      headers={"Authorization": "Bearer forged.token.value"}).status_code == 401
    names = [e["event"] for e in events(siem_file)]
    assert "auth_missing_token" in names
    assert "auth_invalid_token" in names


def test_access_denied_for_wrong_role(client, siem_file, admin_headers):
    created = client.post("/api/admin/users", headers=admin_headers,
                          json={"email": "reg@balance.test", "password": "registrar-pass-12345",
                                "role": "registrar"})
    assert created.status_code == 201
    login = client.post("/api/auth/login",
                        json={"email": "reg@balance.test", "password": "registrar-pass-12345"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/admin/users", headers=headers).status_code == 403
    [denied] = [e for e in events(siem_file) if e["event"] == "access_denied"]
    assert denied["user_id"] == "reg@balance.test"
    assert denied["status"] == 403
    assert denied["path"] == "/api/admin/users"
    assert "role=registrar" in denied["detail"]
    created_events = [e for e in events(siem_file) if e["event"] == "user_created"]
    assert created_events[0]["detail"] == "reg@balance.test (registrar)"


def test_rate_limit_is_logged(client, siem_file):
    for _ in range(11):
        client.post("/api/auth/login", json={"email": "x@evil.test", "password": "wrong-pass"})
    assert any(e["event"] == "rate_limit" and e["status"] == 429 for e in events(siem_file))


def test_unwritable_path_falls_back_to_stdout(tmp_path, capsys):
    from app import siem

    siem.configure(str(tmp_path / "no-such-dir" / "backend.json"))
    try:
        siem.event("test_event", user_id="a")
    finally:
        siem.configure(None)
    assert '"test_event"' in capsys.readouterr().out
