"""Register / sign in / current user. Tokens are sent as ``Authorization: Bearer <token>``."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from floodx.auth import accounts

router = APIRouter()


class RegisterIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)
    name: str = Field(max_length=60)
    role: Literal["user", "rescue_team"] = "user"
    invite_code: str = Field(default="", max_length=64)


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


def current_user(authorization: str | None = Header(default=None)) -> dict:
    token = authorization[7:] if authorization and authorization.lower().startswith("bearer ") else None
    user = accounts.verify_token(token)
    if not user:
        raise HTTPException(401, "Sign in required", headers={"WWW-Authenticate": "Bearer"})
    return user


def _run(fn, *a, **k):
    try:
        return fn(*a, **k)
    except accounts.AccountError as e:
        raise HTTPException(e.status, e.message)


@router.post("/register", status_code=201)
def register(b: RegisterIn) -> dict:
    user = _run(accounts.create_user, b.email, b.password, b.name, b.role, b.invite_code)
    return {"token": accounts.make_token(user), "user": user}


@router.post("/login")
def login(b: LoginIn) -> dict:
    user = _run(accounts.authenticate, b.email, b.password)
    return {"token": accounts.make_token(user), "user": user}


@router.get("/me")
def me(authorization: str | None = Header(default=None)) -> dict:
    return current_user(authorization)
