import pytest
from fastapi.testclient import TestClient

from floodx import notify
from floodx.api.app import create_app
from floodx.api import routes_notify
from floodx.auth import workspace


def test_recipients_parse_validate_dedupe(monkeypatch):
    monkeypatch.setenv("FLOODX_ALERT_EMAILS", "a@x.com, B@X.com ,bad, a@x.com,evil@x.com\r\nBcc: z@z.com")
    assert notify.recipients() == ["a@x.com", "b@x.com"]


def test_header_injection_stripped():
    assert "\n" not in notify.clean_header("Hi\r\nBcc: x@y.com")
    s, b = notify.build_alert_email({"severity": "severe", "dispatch_id": "d1", "event_id": "e1", "total_reach_estimate": 1200})
    assert s == "[FloodX] SEVERE flood alert" and "1,200" in b


def _login(c, email, pw):
    return {"Authorization": "Bearer " + c.post("/api/v1/account/login", json={"email": email, "password": pw}).json()["token"]}


def test_email_endpoint_rules(monkeypatch, tmp_path):
    monkeypatch.setenv("FLOODX_USERS_DB", str(tmp_path / "u.db"))
    monkeypatch.setenv("FLOODX_ALERT_EMAILS", "choudharyaditi4116@gmail.com,choudharyaditi48@gmail.com")
    sent = []

    async def fake_send(session, to, subject, body): sent.append(to); return {"id": "m1"}
    monkeypatch.setattr(workspace, "send_alert_email", fake_send)

    async def fake_find(aid): return {"severity": "extreme", "dispatch_id": aid, "event_id": "e", "total_reach_estimate": 5} if aid == "a1" else None
    monkeypatch.setattr(routes_notify, "_find_alert", fake_find)
    monkeypatch.setattr(routes_notify.oauth, "get_session", lambda sid: {"tokens": {"access_token": "t"}} if sid == "ok" else None)
    from floodx.auth import accounts
    accounts.seed_demo_users()
    with TestClient(create_app()) as c:
        user, rescue = _login(c, "demo.user@floodx.local", "Demo@1234"), _login(c, "rescue.demo@floodx.local", "Rescue@1234")
        assert c.get("/api/v1/notify/recipients").status_code == 401
        assert c.get("/api/v1/notify/recipients", headers=user).json()["recipients"] == ["choudharyaditi4116@gmail.com", "choudharyaditi48@gmail.com"]
        assert c.post("/api/v1/notify/alerts/a1/email?session_id=ok", headers=user).status_code == 403
        assert c.post("/api/v1/notify/alerts/a1/email?session_id=bad", headers=rescue).status_code == 401
        assert c.post("/api/v1/notify/alerts/zzz/email?session_id=ok", headers=rescue).status_code == 404
        r = c.post("/api/v1/notify/alerts/a1/email?session_id=ok", headers=rescue)
        assert r.status_code == 200 and sent == ["choudharyaditi4116@gmail.com", "choudharyaditi48@gmail.com"]
