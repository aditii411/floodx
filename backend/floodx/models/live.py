"""Live ops models: shared GPS positions and rescue-team destination messages."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator

Role = Literal["rescue_team", "user"]
_ID = r"^[\w.\-:@ ]+$"


def _now() -> datetime:
    return datetime.now(timezone.utc)


class LiveLocation(BaseModel):
    actor_id: str = Field(min_length=1, max_length=64, pattern=_ID)
    role: Role
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    label: str = Field(default="", max_length=60)
    updated_at: datetime = Field(default_factory=_now)  # always overwritten server-side


class RescueDispatch(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:10])
    actor_id: str = Field(min_length=1, max_length=64, pattern=_ID)
    role: Role = "rescue_team"
    label: str = Field(default="", max_length=60)
    destination: str = Field(min_length=1, max_length=120)
    target_lat: float | None = Field(default=None, ge=-90, le=90)
    target_lng: float | None = Field(default=None, ge=-180, le=180)
    eta_minutes: int | None = Field(default=None, ge=0, le=1440)
    status_message: str = Field(default="", max_length=280)
    created_at: datetime = Field(default_factory=_now)

    @model_validator(mode="after")
    def _check(self) -> "RescueDispatch":
        if self.role != "rescue_team":
            raise ValueError("only rescue_team actors can send destination messages")
        if (self.target_lat is None) != (self.target_lng is None):
            raise ValueError("target_lat and target_lng must be given together")
        return self
