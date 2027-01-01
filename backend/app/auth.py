"""Single-user login.

There is one password. Where it comes from, first match wins:
  1. the database (set with:  python -m app.set_password <new-password>)
  2. USER_PASSWORD_HASH in .env (a bcrypt hash)
  3. "changeme"

Logging in returns a JWT that the frontend sends as a Bearer token.
The JWT signing secret is JWT_SECRET from .env, or a random one generated on
first use and saved in the database (so logins survive restarts).
"""
import os
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from pydantic import BaseModel
from sqlmodel import Session

from app.database import engine
from app.models import Setting

JWT_ALGORITHM = "HS256"
JWT_EXPIRY_DAYS = 30


class LoginRequest(BaseModel):
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ── Settings table helpers ──────────────────────────────────

def get_setting(key: str) -> str | None:
    with Session(engine) as db:
        row = db.get(Setting, key)
        return row.value if row else None


def set_setting(key: str, value: str) -> None:
    with Session(engine) as db:
        row = db.get(Setting, key) or Setting(key=key, value=value)
        row.value = value
        db.add(row)
        db.commit()


# ── Password ────────────────────────────────────────────────

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str) -> bool:
    stored_hash = get_setting("password_hash") or os.getenv("USER_PASSWORD_HASH")
    if not stored_hash:
        return plain == "changeme"
    return bcrypt.checkpw(plain.encode(), stored_hash.encode())


# ── Tokens ──────────────────────────────────────────────────

def _jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET") or get_setting("jwt_secret")
    if not secret:
        secret = secrets.token_hex(32)
        set_setting("jwt_secret", secret)
    return secret


def create_token() -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=JWT_EXPIRY_DAYS)
    return jwt.encode({"exp": expire, "sub": "user"}, _jwt_secret(), algorithm=JWT_ALGORITHM)


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer())) -> str:
    """FastAPI dependency: rejects the request unless it carries a valid token."""
    try:
        payload = jwt.decode(credentials.credentials, _jwt_secret(), algorithms=[JWT_ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    if payload.get("sub") != "user":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    return "user"
