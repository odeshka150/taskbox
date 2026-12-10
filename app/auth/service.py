import hashlib
import secrets
from datetime import timedelta
from argon2.exceptions import VerificationError, InvalidHashError
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.auth.models import AuthSession
from app.database import utc_now
from app.errors import unauthorized
from app.users.service import by_name, password_hasher

SESSION_TTL = 86400


def digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def login(db: Session, username: str, password: str) -> str:
    user = by_name(db, username)
    if user is None:
        raise unauthorized("Неверное имя пользователя или пароль")
    try:
        password_hasher.verify(user.password_hash, password)
    except (VerificationError, InvalidHashError):
        raise unauthorized("Неверное имя пользователя или пароль") from None
    now = utc_now()
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(user_id=user.id, token_hash=digest(token), created_at=now,
                       expires_at=now + timedelta(seconds=SESSION_TTL)))
    db.commit()
    return token


def resolve_session(db: Session, token: str) -> AuthSession:
    record = db.scalar(select(AuthSession).where(AuthSession.token_hash == digest(token),
                                                 AuthSession.expires_at > utc_now()))
    if record is None:
        raise unauthorized()
    return record


def logout(db: Session, record: AuthSession) -> None:
    db.delete(record)
    db.commit()
