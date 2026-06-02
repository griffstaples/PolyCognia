import os
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
import bcrypt as _bcrypt
from pydantic import BaseModel

security = HTTPBearer()

JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_DAYS = 30

# Single-user: password hash stored in env
_DEFAULT_HASH = _bcrypt.hashpw(b"changeme", _bcrypt.gensalt()).decode()
USER_PASSWORD_HASH = os.getenv("USER_PASSWORD_HASH", _DEFAULT_HASH)


class LoginRequest(BaseModel):
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


def verify_password(plain: str) -> bool:
    return _bcrypt.checkpw(plain.encode(), USER_PASSWORD_HASH.encode())


def create_token() -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=JWT_EXPIRY_DAYS)
    return jwt.encode({"exp": expire, "sub": "user"}, JWT_SECRET, algorithm=JWT_ALGORITHM)


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        if payload.get("sub") != "user":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
        return "user"
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
