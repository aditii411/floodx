"""Email the latest/selected alert to the configured recipients through the Gmail API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from floodx import notify
from floodx.api.routes_account import current_user
from floodx.api.routes_v4 import _state
from floodx.auth import oauth, workspace

router = APIRouter()


async def _find_alert(alert_id: str) -> dict | None:
    store = _state().get("store")
    if store is not None and store.enabled:
        d = await store.get_alert(alert_id)
        if d:
            return d if isinstance(d, dict) else d.model_dump()
    for d in _state().get("flood_state", {}).get("alert_dispatches", []) or []:
        data = d if isinstance(d, dict) else d.model_dump()
        if str(data.get("dispatch_id")) == alert_id:
            return data
    return None


@router.get("/recipients")
async def get_recipients(user: dict = Depends(current_user)) -> dict:
    return {"recipients": notify.recipients()}


@router.post("/alerts/{alert_id}/email")
async def email_alert(alert_id: str, session_id: str = "", user: dict = Depends(current_user)) -> dict:
    """Rescue-team accounts only. ``session_id`` comes from the Google sign-in (/auth/login) and is needed
    because mail is sent from that Google account via the Gmail API."""
    if user["role"] != "rescue_team":
        raise HTTPException(403, "only rescue teams can send alert emails")
    to = notify.recipients()
    if not to:
        raise HTTPException(400, "no valid recipients: set FLOODX_ALERT_EMAILS")
    session = oauth.get_session(session_id)
    if not session:
        raise HTTPException(401, "connect Google first (open /auth/login) and pass its session_id")
    alert = await _find_alert(alert_id)
    if alert is None:
        raise HTTPException(404, "alert not found")
    subject, body = notify.build_alert_email(alert)
    results = {}
    for addr in to:
        r = await workspace.send_alert_email(session, addr, subject, body)
        results[addr] = "error" if "error" in r else "sent"
    return {"alert_id": alert_id, "results": results}
