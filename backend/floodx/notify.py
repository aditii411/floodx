"""Alert email recipients (FLOODX_ALERT_EMAILS, comma separated) and alert email building."""
from __future__ import annotations

import os
import re

_EMAIL = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def recipients() -> list[str]:
    seen: list[str] = []
    for e in os.getenv("FLOODX_ALERT_EMAILS", "").split(","):
        e = e.strip().lower()
        if e and _EMAIL.match(e) and e not in seen:
            seen.append(e)
    return seen


def clean_header(s: str) -> str:
    """Strip CR/LF so values can never inject extra mail headers."""
    return re.sub(r"[\r\n]+", " ", s).strip()


def build_alert_email(d: dict) -> tuple[str, str]:
    sev = str(d.get("severity", "unknown")).upper()
    lines = [f"FloodX flood alert: {sev}", f"Alert ID: {d.get('dispatch_id', '')}", f"Event: {d.get('event_id', '')}",
             f"Estimated reach: {d.get('total_reach_estimate', 0):,} people"]
    for c in (d.get("cell_broadcasts") or [])[:3]:
        c = c if isinstance(c, dict) else c.model_dump()
        txt = c.get("message") or c.get("text") or ""
        if txt:
            lines.append(f"Cell broadcast: {txt}")
    lines.append("This message was sent by FloodX. Follow instructions from local authorities.")
    return clean_header(f"[FloodX] {sev} flood alert"), "\n".join(lines)
