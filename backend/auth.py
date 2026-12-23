"""JWT Authentication, password hashing, and role-based access dependencies."""

from __future__ import annotations

import hmac
from datetime import datetime, timedelta, timezone
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr, Field

from backend.config import get_settings
from backend.db import db

router = APIRouter(prefix="/auth", tags=["Authentication"])

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    role: Literal["student", "warden"] = "student"
    invite_code: Optional[str] = Field(default=None, max_length=128)
    hostel_block: Optional[str] = Field(default=None, max_length=50)
    room_number: Optional[str] = Field(default=None, max_length=20)
    phone: Optional[str] = Field(default=None, max_length=30)
    telegram_chat_id: Optional[str] = Field(default=None, max_length=64)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    hostel_block: Optional[str] = None
    room_number: Optional[str] = None
    phone: Optional[str] = None
    telegram_chat_id: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(
    subject: dict[str, Any], expires_minutes: Optional[int] = None
) -> str:
    cfg = get_settings()
    expire_delta = timedelta(
        minutes=expires_minutes or cfg.jwt_access_token_expire_minutes
    )
    payload = {
        **subject,
        "exp": datetime.now(timezone.utc) + expire_delta,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, cfg.jwt_secret_key, algorithm=cfg.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    cfg = get_settings()
    try:
        return jwt.decode(
            token, cfg.jwt_secret_key, algorithms=[cfg.jwt_algorithm]
        )
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def _row_to_user_out(row: dict[str, Any]) -> UserOut:
    return UserOut(
        id=int(row["id"]),
        name=row["name"],
        email=row["email"],
        role=row["role"],
        hostel_block=row.get("hostel_block"),
        room_number=row.get("room_number"),
        phone=row.get("phone"),
        telegram_chat_id=row.get("telegram_chat_id"),
    )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> dict[str, Any]:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token subject",
        )
    user = db.fetch_one(
        """
        SELECT id, name, email, role, hostel_block, room_number, phone, telegram_chat_id, created_at
        FROM users WHERE id = %s
        """,
        (int(user_id),),
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found",
        )
    return user


def require_role(*allowed_roles: str):
    """Dependency factory enforcing role-based access control."""

    def _checker(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if current_user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required role: {', '.join(allowed_roles)}",
            )
        return current_user

    return _checker


require_student = require_role("student")
require_warden = require_role("warden")


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: RegisterRequest) -> TokenResponse:
    if payload.role == "warden":
        cfg = get_settings()
        if not cfg.warden_invite_code or not payload.invite_code or not hmac.compare_digest(
            payload.invite_code.strip(), cfg.warden_invite_code
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="A valid warden invite code is required to register as a warden",
            )

    existing = db.fetch_one(
        "SELECT id FROM users WHERE email = %s", (payload.email.lower(),)
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user_id = db.execute(
        """
        INSERT INTO users
            (name, email, password_hash, role, hostel_block, room_number, phone, telegram_chat_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            payload.name.strip(),
            payload.email.lower(),
            hash_password(payload.password),
            payload.role,
            payload.hostel_block,
            payload.room_number,
            payload.phone,
            payload.telegram_chat_id,
        ),
    )
    user = db.fetch_one(
        """
        SELECT id, name, email, role, hostel_block, room_number, phone, telegram_chat_id
        FROM users WHERE id = %s
        """,
        (user_id,),
    )
    assert user is not None
    token = create_access_token({"sub": str(user["id"]), "role": user["role"], "email": user["email"]})
    return TokenResponse(access_token=token, user=_row_to_user_out(user))


@router.post("/login", response_model=TokenResponse)
def login_user(payload: LoginRequest) -> TokenResponse:
    user = db.fetch_one(
        """
        SELECT id, name, email, password_hash, role, hostel_block, room_number, phone, telegram_chat_id
        FROM users WHERE email = %s
        """,
        (payload.email.lower(),),
    )
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token = create_access_token({"sub": str(user["id"]), "role": user["role"], "email": user["email"]})
    return TokenResponse(access_token=token, user=_row_to_user_out(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: dict[str, Any] = Depends(get_current_user)) -> UserOut:
    return _row_to_user_out(current_user)
