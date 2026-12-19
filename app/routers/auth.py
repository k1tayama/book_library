from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from pydantic import ValidationError
from .. import models
from ..config import SESSION_COOKIE, SESSION_DAYS
from ..dependencies import CurrentUser, DbDep
from ..schemas import LoginIn, RegisterIn, errors_ru
from ..security import create_session, delete_session, hash_password, verify_password
from ..templating import render

router = APIRouter()

def _login_response(db, user, next_url="/"):
    token = create_session(db, user)
    resp = RedirectResponse(next_url, status_code=303)
    resp.set_cookie(SESSION_COOKIE, token, max_age=SESSION_DAYS * 86400,
                    httponly=True, samesite="lax")
    return resp

@router.get("/register")
def register_page(request: Request, user: CurrentUser):
    if user:
        return RedirectResponse("/books", 303)
    return render(request, "auth/register.html", form={})

@router.post("/register")
async def register(request: Request, db: DbDep):
    form = dict(await request.form())
    try:
        data = RegisterIn.model_validate(form)
    except ValidationError as e:
        return render(request, "auth/register.html", errors=errors_ru(e), form=form, status_code=422)
    exists = db.query(models.User).filter(
        (models.User.username == data.username) | (models.User.email == data.email)
    ).first()
    if exists:
        return render(request, "auth/register.html",
                      errors=["Логин или email уже заняты"], form=form, status_code=422)
    user = models.User(username=data.username, email=data.email,
                       password_hash=hash_password(data.password))
    db.add(user)
    db.commit()
    return _login_response(db, user)

@router.get("/login")
def login_page(request: Request, user: CurrentUser):
    if user:
        return RedirectResponse("/books", 303)
    return render(request, "auth/login.html", form={})

@router.post("/login")
async def login(request: Request, db: DbDep):
    form = dict(await request.form())
    try:
        data = LoginIn.model_validate(form)
    except ValidationError as e:
        return render(request, "auth/login.html", errors=errors_ru(e), form=form, status_code=422)
    user = db.query(models.User).filter(models.User.username == data.username).first()
    if not user or not verify_password(data.password, user.password_hash):
        return render(request, "auth/login.html",
                      errors=["Неверный логин или пароль"], form=form, status_code=422)
    nxt = form.get("next") or "/"
    if not nxt.startswith("/") or nxt.startswith("//"):
        nxt = "/"
    return _login_response(db, user, nxt)

@router.post("/logout")
def logout(request: Request, db: DbDep):
    delete_session(db, request.cookies.get(SESSION_COOKIE))
    resp = RedirectResponse("/?m=logged_out", status_code=303)
    resp.delete_cookie(SESSION_COOKIE)
    return resp