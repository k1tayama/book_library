from math import ceil
from urllib.parse import urlencode
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy import func, or_, select
from .. import models
from ..dependencies import DbDep, UserDep
from ..exceptions import AccessDeniedError, NotFoundError
from ..schemas import BookIn, ProgressIn, StatusIn, apply_progress_rules, errors_ru
from ..templating import render

router = APIRouter()
PER_PAGE = 8

def get_book(db, book_id: int) -> models.Book:
    book = db.get(models.Book, book_id)
    if not book:
        raise NotFoundError("Книга не найдена")
    return book

def check_access(book: models.Book, user: models.User):
    if user.role != "admin" and book.user_id != user.id:
        raise AccessDeniedError("Это книга из чужой библиотеки")

def book_payload(book: models.Book) -> dict:
    return {"ok": True, "id": book.id, "pages_read": book.pages_read,
            "pages_total": book.pages_total, "percent": book.percent,
            "status": book.status, "status_label": book.status_label}

def book_form_dict(book: models.Book) -> dict:
    return {"title": book.title, "author": book.author,
            "year": book.year if book.year is not None else "",
            "category_id": book.category_id or "", "status": book.status,
            "pages_total": book.pages_total, "pages_read": book.pages_read,
            "description": book.description or ""}

def all_categories(db):
    return db.scalars(select(models.Category).order_by(models.Category.name)).all()

@router.get("/books")
def books_list(request: Request, db: DbDep, user: UserDep,
               q: str = "", status: str = "", category: str = "",
               sort: str = "new", page: int = 1):
    cat_id = int(category) if category.isdigit() else 0
    stmt = select(models.Book)
    if user.role != "admin":
        stmt = stmt.where(models.Book.user_id == user.id)
    if q:
        stmt = stmt.where(or_(models.Book.title.ilike(f"%{q}%"),
                              models.Book.author.ilike(f"%{q}%")))
    if status in models.STATUSES:
        stmt = stmt.where(models.Book.status == status)
    if cat_id:
        stmt = stmt.where(models.Book.category_id == cat_id)
    orders = {"new": models.Book.created_at.desc(),
              "title": models.Book.title.asc(),
              "year": models.Book.year.desc().nullslast(),
              "progress": models.Book.pages_read.desc()}
    stmt = stmt.order_by(orders.get(sort, orders["new"]))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    pages = max(1, ceil(total / PER_PAGE))
    page = min(max(1, page), pages)
    books = db.scalars(stmt.offset((page - 1) * PER_PAGE).limit(PER_PAGE)).all()
    qs = urlencode({k: v for k, v in
                    {"q": q, "status": status, "category": cat_id, "sort": sort}.items() if v})
    return render(request, "books/list.html", user=user, books=books, total=total,
                  q=q, status=status, category=cat_id, sort=sort,
                  page=page, pages=pages, qs=qs, categories=all_categories(db))

@router.get("/books/new")
def book_new_page(request: Request, db: DbDep, user: UserDep):
    return render(request, "books/form.html", user=user, book=None,
                  form={}, categories=all_categories(db))

@router.post("/books/new")
async def book_create(request: Request, db: DbDep, user: UserDep):
    form = dict(await request.form())
    try:
        data = apply_progress_rules(BookIn.model_validate(form))
    except ValidationError as e:
        return render(request, "books/form.html", user=user, book=None, form=form,
                      categories=all_categories(db), errors=errors_ru(e), status_code=422)
    if data.category_id and not db.get(models.Category, data.category_id):
        return render(request, "books/form.html", user=user, book=None, form=form,
                      categories=all_categories(db),
                      errors=["Выбранная категория не существует"], status_code=422)
    book = models.Book(**data.model_dump(), user_id=user.id)
    db.add(book)
    db.commit()
    return RedirectResponse(f"/books/{book.id}?m=book_created", status_code=303)

@router.get("/books/{book_id}")
def book_detail(book_id: int, request: Request, db: DbDep, user: UserDep):
    book = get_book(db, book_id)
    check_access(book, user)
    reviews = db.scalars(select(models.Review)
                         .where(models.Review.book_id == book.id)
                         .order_by(models.Review.created_at.desc())).all()
    my_review = next((r for r in reviews if r.user_id == user.id), None)
    return render(request, "books/detail.html", user=user, book=book,
                  reviews=reviews, my_review=my_review)

@router.get("/books/{book_id}/edit")
def book_edit_page(book_id: int, request: Request, db: DbDep, user: UserDep):
    book = get_book(db, book_id)
    check_access(book, user)
    return render(request, "books/form.html", user=user, book=book,
                  form=book_form_dict(book), categories=all_categories(db))

@router.post("/books/{book_id}/edit")
async def book_update(book_id: int, request: Request, db: DbDep, user: UserDep):
    book = get_book(db, book_id)
    check_access(book, user)
    form = dict(await request.form())
    try:
        data = apply_progress_rules(BookIn.model_validate(form))
    except ValidationError as e:
        return render(request, "books/form.html", user=user, book=book, form=form,
                      categories=all_categories(db), errors=errors_ru(e), status_code=422)
    for key, value in data.model_dump().items():
        setattr(book, key, value)
    db.commit()
    return RedirectResponse(f"/books/{book.id}?m=book_updated", status_code=303)

@router.post("/books/{book_id}/delete")
def book_delete(book_id: int, db: DbDep, user: UserDep):
    book = get_book(db, book_id)
    check_access(book, user)
    db.delete(book)  
    db.commit()
    return RedirectResponse("/books?m=book_deleted", status_code=303)


@router.post("/api/books/{book_id}/progress")
async def api_progress(book_id: int, request: Request, db: DbDep, user: UserDep):
    book = get_book(db, book_id)
    check_access(book, user)
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    try:
        data = ProgressIn.model_validate(payload)
    except ValidationError as e:
        return JSONResponse({"detail": "; ".join(errors_ru(e))}, status_code=422)
    if book.pages_total == 0 and data.pages_read > 0:
        return JSONResponse({"detail": "Сначала укажите общее число страниц в книге"}, status_code=422)
    if book.pages_total and data.pages_read > book.pages_total:
        return JSONResponse({"detail": f"В книге только {book.pages_total} страниц"}, status_code=422)
    book.pages_read = data.pages_read
    if book.pages_total:
        if book.pages_read >= book.pages_total:
            book.pages_read = book.pages_total
            book.status = "finished"
        elif book.pages_read > 0:
            book.status = "reading"
        else:
            book.status = "planned"
    db.commit()
    return book_payload(book)

@router.post("/api/books/{book_id}/status")
async def api_status(book_id: int, request: Request, db: DbDep, user: UserDep):
    book = get_book(db, book_id)
    check_access(book, user)
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    try:
        data = StatusIn.model_validate(payload)
    except ValidationError as e:
        return JSONResponse({"detail": "; ".join(errors_ru(e))}, status_code=422)
    book.status = data.status
    if book.status == "finished" and book.pages_total:
        book.pages_read = book.pages_total
    if book.status == "planned":
        book.pages_read = 0
    db.commit()
    return book_payload(book)