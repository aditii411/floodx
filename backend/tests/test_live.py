"""Live tracking + rescue messaging: signed-in identity, REST rules, and the /ws/flood fan-out."""
import pytest
from fastapi.testclient import TestClient

from floodx import demo
from floodx.api import routes_live as live
from floodx.api.app import create_app
from floodx.auth import accounts

A = "/api/v1/account"; L = "/api/v1/live"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("FLOODX_USERS_DB", str(tmp_path / "u.db"))
    monkeypatch.setenv("FLOODX_RESCUE_INVITE_CODE", "code123")
    live.reset()
    with TestClient(create_app()) as c:  # lifespan on => event-bus->WS bridge is live
        yield c
    live.reset()


def signup(c, name, role="user"):
    r = c.post(f"{A}/register", json={"email": f"{name}@x.org", "password": "Flood2026x", "name": name, "role": role, "invite_code": "code123"}).json()
    return {"Authorization": "Bearer " + r["token"]}, r["token"], r["user"]


def body(lat=27.7, lng=85.3, **k):
    return {"actor_id": "spoof", "role": "rescue_team", "lat": lat, "lng": lng, "label": "spoof", **k}


def test_login_required(client):
    assert client.get(f"{L}/locations").status_code == 401
    assert client.post(f"{L}/location", json=body()).status_code == 401
    assert client.post(f"{L}/dispatch", json={"actor_id": "x", "destination": "Y"}).status_code == 401


def test_identity_comes_from_session_not_body(client):
    h, _, u = signup(client, "asha")
    r = client.post(f"{L}/location", json=body(), headers=h).json()
    assert r["actor_id"] == u["id"] and r["role"] == "user" and r["label"] == "asha"      # spoofed fields ignored
    assert client.post(f"{L}/location", json=body(lat=91), headers=h).status_code == 422
    h2, _, u2 = signup(client, "boat1", "rescue_team")
    client.post(f"{L}/location", json=body(), headers=h2)
    got = {x["actor_id"]: x["role"] for x in client.get(f"{L}/locations", headers=h).json()}
    assert got == {u["id"]: "user", u2["id"]: "rescue_team"}
    assert client.delete(f"{L}/location/{u2['id']}", headers=h).status_code == 403
    assert client.delete(f"{L}/location/{u['id']}", headers=h).json()["removed"] is True


def test_only_rescue_teams_dispatch(client):
    hu, _, _ = signup(client, "asha")
    hr, _, ur = signup(client, "boat1", "rescue_team")
    ok = {"actor_id": "x", "destination": "Teku Bridge", "target_lat": 27.69, "target_lng": 85.31, "eta_minutes": 12, "status_message": "En route"}
    assert client.post(f"{L}/dispatch", json=ok, headers=hu).status_code == 403
    r = client.post(f"{L}/dispatch", json=ok, headers=hr).json()
    assert r["actor_id"] == ur["id"] and r["label"] == "boat1"
    assert client.post(f"{L}/dispatch", json={**ok, "target_lng": None}, headers=hr).status_code == 422
    assert client.get(f"{L}/dispatches", headers=hu).json()[0]["destination"] == "Teku Bridge"


def test_ws_signed_in_clients_share_live_data(client):
    ha, ta, ua = signup(client, "asha")
    hb, tb, ub = signup(client, "boat1", "rescue_team")
    client.post(f"{L}/location", json=body(), headers=hb)
    with client.websocket_connect(f"/ws/flood?token={ta}") as a, client.websocket_connect(f"/ws/flood?token={tb}") as b, client.websocket_connect("/ws/flood") as anon:
        snap = a.receive_json(); b.receive_json()
        assert snap["data"]["live_locations"][0]["actor_id"] == ub["id"]
        assert anon.receive_json()["data"]["live_locations"] == []            # anonymous sockets see no live ops data
        a.send_json({"type": "location_update", "data": {"actor_id": "spoof", "role": "rescue_team", "lat": 27.71, "lng": 85.31}})
        for ws in (a, b):
            m = ws.receive_json(); assert m["type"] == "live_location" and m["data"]["actor_id"] == ua["id"] and m["data"]["role"] == "user"
        a.send_json({"type": "rescue_dispatch", "data": {"destination": "Hospital"}})
        assert a.receive_json()["type"] == "live_error"                       # a plain user cannot dispatch
        b.send_json({"type": "rescue_dispatch", "data": {"destination": "Hospital", "status_message": "go"}})
        for ws in (a, b):
            m = ws.receive_json(); assert m["type"] == "rescue_dispatch" and m["data"]["actor_id"] == ub["id"]
        anon.send_json({"type": "location_update", "data": {"lat": 1, "lng": 1}})
        assert anon.receive_json()["type"] == "live_error"
        a.send_text("not json"); a.send_json({"type": "ping"})
        assert a.receive_json()["type"] == "pong"


@pytest.mark.asyncio
async def test_demo_simulator_populates_actors():
    live.reset()
    await demo.tick(0.0); await demo.seed_dispatches()
    ids = {x["actor_id"] for x in live.list_locations()}
    assert {"demo-u1", "demo-r1"} <= ids and len(ids) == 7 and len(live.list_dispatches()) == 3
    live.reset()
