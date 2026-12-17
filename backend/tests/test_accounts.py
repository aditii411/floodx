"""Register / login / session tokens, rescue invite code, brute-force limit, demo seeding."""
import pytest
from fastapi.testclient import TestClient

from floodx.api.app import create_app
from floodx.auth import accounts

A = "/api/v1/account"
GOOD = {"email": "Asha@Example.com", "password": "Flood2026x", "name": "Asha"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("FLOODX_USERS_DB", str(tmp_path / "u.db"))
    monkeypatch.setenv("FLOODX_RESCUE_INVITE_CODE", "code123")
    accounts._fails.clear()
    with TestClient(create_app()) as c:
        yield c


def test_register_login_me(client):
    r = client.post(f"{A}/register", json=GOOD)
    assert r.status_code == 201 and r.json()["user"]["role"] == "user" and r.json()["user"]["email"] == "asha@example.com"
    assert "pw_hash" not in r.text and "password" not in r.json()["user"]
    t = client.post(f"{A}/login", json={"email": "ASHA@example.com", "password": GOOD["password"]}).json()["token"]
    assert client.get(f"{A}/me", headers={"Authorization": f"Bearer {t}"}).json()["name"] == "Asha"


def test_validation_and_duplicates(client):
    assert client.post(f"{A}/register", json={**GOOD, "email": "nope"}).status_code == 422
    assert client.post(f"{A}/register", json={**GOOD, "password": "short1"}).status_code == 422
    assert client.post(f"{A}/register", json={**GOOD, "password": "onlyletters"}).status_code == 422
    assert client.post(f"{A}/register", json=GOOD).status_code == 201
    assert client.post(f"{A}/register", json={**GOOD, "email": "asha@example.com"}).status_code == 409


def test_rescue_signup_needs_invite_code(client):
    body = {**GOOD, "role": "rescue_team"}
    assert client.post(f"{A}/register", json=body).status_code == 403
    assert client.post(f"{A}/register", json={**body, "invite_code": "wrong"}).status_code == 403
    assert client.post(f"{A}/register", json={**body, "invite_code": "code123"}).json()["user"]["role"] == "rescue_team"


def test_bad_login_and_lockout(client):
    client.post(f"{A}/register", json=GOOD)
    for _ in range(5):
        assert client.post(f"{A}/login", json={"email": GOOD["email"], "password": "wrongpass1"}).status_code == 401
    assert client.post(f"{A}/login", json={"email": GOOD["email"], "password": GOOD["password"]}).status_code == 429
    assert client.post(f"{A}/login", json={"email": "ghost@example.com", "password": "whatever1"}).status_code == 401


def test_tokens_cannot_be_forged_or_expired(client, monkeypatch):
    u = client.post(f"{A}/register", json=GOOD).json()
    tok = u["token"]
    assert accounts.verify_token(tok + "x") is None and accounts.verify_token("a.b") is None and accounts.verify_token(None) is None
    assert client.get(f"{A}/me").status_code == 401
    monkeypatch.setenv("FLOODX_TOKEN_TTL_HOURS", "-1")
    assert accounts.verify_token(accounts.make_token(u["user"])) is None


def test_demo_accounts_seed_once_and_login(client):
    assert len(accounts.seed_demo_users()) == 2 and accounts.seed_demo_users() == []
    r = client.post(f"{A}/login", json={"email": "rescue.demo@floodx.local", "password": "Rescue@1234"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "rescue_team" and r.json()["user"]["is_demo"]
