import hashlib
import hmac
import secrets
from datetime import timedelta
from sqlalchemy.orm import Session
from . import models
from .config import SESSION_DAYS
from .models import utcnow

ITERATIONS = 200_000

def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS)
    return f"{salt}${dk.hex()}"

def verify_password(password: str, stored: str) -> bool:
    try:
        salt, expected = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS)
        return hmac.compare_digest(dk.hex(), expected)
    except (ValueError, AttributeError):
        return False

def create_session(db: Session, user: models.User) -> str:
    token = secrets.token_urlsafe(32)
    db.add(models.UserSession(
        token=token, user_id=user.id,
        expires_at=utcnow() + timedelta(days=SESSION_DAYS),
    ))
    db.commit()
    return token

def get_user_by_token(db: Session, token: str | None) -> models.User | None:
    if not token:
        return None
    s = db.get(models.UserSession, token)
    if s is None:
        return None
    if s.expires_at < utcnow():
        db.delete(s)
        db.commit()
        return None
    return s.user

def delete_session(db: Session, token: str | None) -> None:
    if token:
        s = db.get(models.UserSession, token)
        if s:
            db.delete(s)
            db.commit()