from typing import Annotated
from fastapi import Depends, Request
from sqlalchemy.orm import Session
from .config import SESSION_COOKIE
from .database import SessionLocal
from .exceptions import AccessDeniedError, AuthRequiredError
from .models import User
from .security import get_user_by_token

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

DbDep = Annotated[Session, Depends(get_db)]

def get_current_user(request: Request, db: DbDep):
    return get_user_by_token(db, request.cookies.get(SESSION_COOKIE))

CurrentUser = Annotated[User | None, Depends(get_current_user)]

def require_user(user: CurrentUser):
    if user is None:
        raise AuthRequiredError()
    return user

def require_admin(user: Annotated[User, Depends(require_user)]):
    if user.role != "admin":
        raise AccessDeniedError("Этот раздел доступен только администратору")
    return user

UserDep = Annotated[User, Depends(require_user)]
AdminDep = Annotated[User, Depends(require_admin)]