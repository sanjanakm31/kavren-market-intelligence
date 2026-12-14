from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import User, UserSession


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(db: Session, user: User) -> str:
    now = utc_now()
    db.execute(delete(UserSession).where(UserSession.expires_at < now))
    raw_token = secrets.token_urlsafe(48)
    session = UserSession(
        user_id=user.id,
        token_hash=token_digest(raw_token),
        expires_at=now + timedelta(days=get_settings().session_ttl_days),
    )
    db.add(session)
    db.commit()
    return raw_token


def resolve_session(db: Session, token: str | None) -> User | None:
    if not token or len(token) > 256:
        return None
    session = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == token_digest(token),
            UserSession.revoked_at.is_(None),
        )
    )
    if session is None:
        return None
    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= utc_now():
        session.revoked_at = utc_now()
        db.commit()
        return None
    user = db.get(User, session.user_id)
    return user if user and user.is_active else None


def revoke_session(db: Session, token: str | None) -> None:
    if not token:
        return
    session = db.scalar(select(UserSession).where(UserSession.token_hash == token_digest(token)))
    if session and session.revoked_at is None:
        session.revoked_at = utc_now()
        db.commit()
