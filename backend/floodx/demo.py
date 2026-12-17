"""Demo data: demo accounts, plus simulated citizens and rescue teams moving around Kathmandu
and a few rescue destination messages, so Live Ops looks alive with zero setup.
Disable with FLOODX_DEMO_DATA=0. Demo actors use ids starting ``demo-`` (real ids never do)."""
from __future__ import annotations

import asyncio, math, os

from floodx.auth import accounts
from floodx.api import routes_live as live
from floodx.models.live import LiveLocation, RescueDispatch

CENTER = (27.7172, 85.3240)
USERS = [("demo-u1", "Sita (demo)", .010, .6), ("demo-u2", "Ram (demo)", .016, 2.1), ("demo-u3", "Maya (demo)", .022, 3.7), ("demo-u4", "Bikash (demo)", .028, 5.0)]
TEAMS = [("demo-r1", "Rescue Alpha (demo)", .014, 1.0), ("demo-r2", "Rescue Bravo (demo)", .020, 2.8), ("demo-r3", "Rescue Charlie (demo)", .026, 4.4)]
DISPATCHES = [
    ("demo-r1", "Rescue Alpha (demo)", "Teku Bridge", 27.6945, 85.3017, 12, "Evacuating 6 people by boat"),
    ("demo-r2", "Rescue Bravo (demo)", "Bir Hospital", 27.7056, 85.3135, 8, "Moving injured to hospital"),
    ("demo-r3", "Rescue Charlie (demo)", "Balkhu shelter", 27.6860, 85.2970, 20, "Delivering food and blankets"),
]


def enabled() -> bool:
    return os.getenv("FLOODX_DEMO_DATA", "1") == "1"


async def tick(t: float) -> None:
    for role, rows in (("user", USERS), ("rescue_team", TEAMS)):
        for aid, label, r, ph in rows:
            a = t * (.05 if role == "user" else .08) + ph
            await live.ingest_location(LiveLocation(actor_id=aid, role=role, label=label,
                lat=CENTER[0] + r * math.sin(a), lng=CENTER[1] + r * math.cos(a)))


async def seed_dispatches() -> None:
    for aid, label, dest, lat, lng, eta, msg in DISPATCHES:
        await live.ingest_dispatch(RescueDispatch(actor_id=aid, label=label, destination=dest, target_lat=lat, target_lng=lng, eta_minutes=eta, status_message=msg))


async def _loop() -> None:
    t = 0.0
    await seed_dispatches()
    while True:
        await tick(t)
        t += 5
        await asyncio.sleep(5)


async def start() -> asyncio.Task | None:
    if not enabled():
        return None
    accounts.seed_demo_users()
    return asyncio.create_task(_loop())
