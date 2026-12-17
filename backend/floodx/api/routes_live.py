"""Live ops: bidirectional rescue-team/user location sharing + rescue destination messaging.

State is in-memory (positions expire after STALE_AFTER_S). Every change is emitted on the
event bus (channels ``live_location``, ``live_location_removed``, ``rescue_dispatch``), which
the existing bus->WebSocket bridge forwards to all clients on /ws/flood as {type, data, ts}.
All endpoints need a signed-in user; actor_id/role/label are taken from the session, never the request body.
"""
from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException

from floodx.api.app import get_event_bus
from floodx.api.routes_account import current_user
from floodx.models.live import LiveLocation, RescueDispatch

router = APIRouter()
STALE_AFTER_S = 300
MAX_ACTORS = 500
_locations: dict[str, LiveLocation] = {}
_dispatches: deque[RescueDispatch] = deque(maxlen=50)  # newest first


def _prune() -> None:
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=STALE_AFTER_S)
    for k in [k for k, v in _locations.items() if v.updated_at < cutoff]:
        del _locations[k]


def reset() -> None:
    _locations.clear(); _dispatches.clear()


def list_locations() -> list[dict]:
    _prune()
    return [v.model_dump(mode="json") for v in _locations.values()]


def list_dispatches() -> list[dict]:
    return [d.model_dump(mode="json") for d in _dispatches]


async def ingest_location(loc: LiveLocation) -> dict:
    _prune()
    old = _locations.get(loc.actor_id)
    if old and old.role != loc.role:
        raise ValueError("actor_id is already registered with a different role")
    if not old and len(_locations) >= MAX_ACTORS:
        raise OverflowError("too many live actors")
    loc.updated_at = datetime.now(timezone.utc)
    _locations[loc.actor_id] = loc
    payload = loc.model_dump(mode="json")
    await get_event_bus().emit("live_location", payload)
    return payload


async def remove_location(actor_id: str) -> bool:
    gone = _locations.pop(actor_id, None) is not None
    if gone:
        await get_event_bus().emit("live_location_removed", {"actor_id": actor_id})
    return gone


async def ingest_dispatch(d: RescueDispatch) -> dict:
    d.created_at = datetime.now(timezone.utc)
    _dispatches.appendleft(d)
    payload = d.model_dump(mode="json")
    await get_event_bus().emit("rescue_dispatch", payload)
    return payload


def _http(e: Exception) -> HTTPException:
    return HTTPException(429 if isinstance(e, OverflowError) else 409, str(e))


@router.get("/locations")
async def get_locations(user: dict = Depends(current_user)) -> list[dict]:
    return list_locations()


@router.post("/location")
async def post_location(loc: LiveLocation, user: dict = Depends(current_user)) -> dict:
    loc.actor_id, loc.role, loc.label = user["id"], user["role"], user["name"]  # identity comes from the session
    try:
        return await ingest_location(loc)
    except (ValueError, OverflowError) as e:
        raise _http(e)


@router.delete("/location/{actor_id}")
async def delete_location(actor_id: str, user: dict = Depends(current_user)) -> dict:
    if actor_id != user["id"]:
        raise HTTPException(403, "You can only stop your own sharing")
    return {"removed": await remove_location(actor_id)}


@router.get("/dispatches")
async def get_dispatches(user: dict = Depends(current_user)) -> list[dict]:
    return list_dispatches()


@router.post("/dispatch")
async def post_dispatch(d: RescueDispatch, user: dict = Depends(current_user)) -> dict:
    if user["role"] != "rescue_team":
        raise HTTPException(403, "Only rescue teams can send destination messages")
    d.actor_id, d.role, d.label = user["id"], "rescue_team", user["name"]
    return await ingest_dispatch(d)
