from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from starlette.exceptions import HTTPException as StarletteHTTPException
from . import models  
from .database import Base, engine
from .dependencies import CurrentUser, DbDep
from .exceptions import AppError, AuthRequiredError
from .models import STATUSES
from .routers import auth, books, categories, import_data, reviews
from .templating import BASE_DIR, render

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(title="Личная библиотека", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
app.include_router(auth.router)
app.include_router(books.router)
app.include_router(categories.router)
app.include_router(reviews.router)
app.include_router(import_data.router)

def _wants_json(request: Request) -> bool:
    return request.url.path.startswith("/api/")

@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    if _wants_json(request):
        return JSONResponse({"detail": exc.message}, status_code=exc.status_code)
    if isinstance(exc, AuthRequiredError):
        return RedirectResponse(f"/login?next={request.url.path}", status_code=303)
    return render(request, "errors/error.html", status_code=exc.status_code,
                  code=exc.status_code, message=exc.message)

@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    if _wants_json(request):
        return JSONResponse({"detail": str(exc.detail)}, status_code=exc.status_code)
    message = "Страница не найдена" if exc.status_code == 404 else str(exc.detail)
    return render(request, "errors/error.html", status_code=exc.status_code,
                  code=exc.status_code, message=message)

@app.get("/")
def index(request: Request, db: DbDep, user: CurrentUser):
    if not user:
        return render(request, "index.html")
    mine = models.Book.user_id == user.id
    stats = {s: db.scalar(select(func.count()).select_from(models.Book)
                        .where(mine, models.Book.status == s)) for s in STATUSES}
    pages_read = db.scalar(select(func.coalesce(func.sum(models.Book.pages_read), 0)).where(mine))
    reading = db.scalars(select(models.Book).where(mine, models.Book.status == "reading")
                         .order_by(models.Book.created_at.desc()).limit(3)).all()
    recent = db.scalars(select(models.Book).where(mine)
                        .order_by(models.Book.created_at.desc()).limit(4)).all()
    return render(request, "index.html", user=user, stats=stats,
                  total_books=sum(stats.values()), pages_read=pages_read,
                  reading=reading, recent=recent)