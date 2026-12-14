from __future__ import annotations

import re
from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models import User
from app.services.security.passwords import hash_password, verify_password
from app.services.security.sessions import create_session, revoke_session

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])


class SignUpRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=10, max_length=128)

    @field_validator("full_name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Enter your full name.")
        return value

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+", value):
            raise ValueError("Enter a valid email address.")
        return value


class SignInRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


def user_payload(user: User) -> dict:
    created_at = user.created_at
    if created_at and created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "created_at": created_at.isoformat() if created_at else None,
    }


def set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.secure_session_cookie,
        samesite="lax",
        path="/",
    )


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def sign_up(payload: SignUpRequest, response: Response, db: Session = Depends(get_db)) -> dict:
    if db.scalar(select(User.id).where(User.email == payload.email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists. Sign in instead.")
    user = User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists.") from exc
    token = create_session(db, user)
    set_session_cookie(response, token)
    return {"user": user_payload(user), "message": "Your account is ready."}


@router.post("/login")
def sign_in(payload: SignInRequest, response: Response, db: Session = Depends(get_db)) -> dict:
    user = db.scalar(select(User).where(User.email == payload.email))
    # Run a comparable hash operation for unknown accounts to reduce timing-based account enumeration.
    valid = verify_password(payload.password, user.password_hash) if user else verify_password(
        payload.password,
        'pbkdf2_sha256$600000$a2F2cmVuLWR1bW15LXNhbHQ$LcIttzFYinjvyvqL4RHz3sx-SD-Jd0xrdHN8GY6FswY',
    )
    if not user or not valid or not user.is_active:
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    token = create_session(db, user)
    set_session_cookie(response, token)
    return {"user": user_payload(user), "message": "Signed in successfully."}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def sign_out(request: Request, response: Response, db: Session = Depends(get_db)) -> Response:
    settings = get_settings()
    revoke_session(db, request.cookies.get(settings.session_cookie_name))
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        secure=settings.secure_session_cookie,
        httponly=True,
        samesite="lax",
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me")
def current_account(user: User = Depends(get_current_user)) -> dict:
    return {"user": user_payload(user)}
