from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from pydantic import ValidationError
from sqlalchemy import func, select, update
from .. import models
from ..dependencies import AdminDep, DbDep, UserDep
from ..exceptions import NotFoundError
from ..schemas import CategoryIn, errors_ru
from ..templating import render

router = APIRouter()

def get_category(db, category_id: int) -> models.Category:
    cat = db.get(models.Category, category_id)
    if not cat:
        raise NotFoundError("Категория не найдена")
    return cat

@router.get("/categories")
def categories_list(request: Request, db: DbDep, user: UserDep):
    cats = db.scalars(select(models.Category).order_by(models.Category.name)).all()
    stmt = select(models.Book.category_id, func.count(models.Book.id)).group_by(models.Book.category_id)
    if user.role != "admin":
        stmt = stmt.where(models.Book.user_id == user.id)
    counts = dict(db.execute(stmt).all())
    return render(request, "categories/list.html", user=user, categories=cats, counts=counts)

def _save(request, db, form, cat=None):
    try:
        data = CategoryIn.model_validate(form)
    except ValidationError as e:
        return render(request, "categories/form.html", cat=cat, form=form,
                      errors=errors_ru(e), status_code=422, user=None)
    dup = db.scalar(select(models.Category).where(func.lower(models.Category.name) == data.name.lower()))
    if dup and (cat is None or dup.id != cat.id):
        return render(request, "categories/form.html", cat=cat, form=form,
                      errors=["Категория с таким названием уже есть"], status_code=422, user=None)
    if cat is None:
        cat = models.Category(name=data.name, description=data.description)
        db.add(cat)
        msg = "category_created"
    else:
        cat.name, cat.description = data.name, data.description
        msg = "category_updated"
    db.commit()
    return RedirectResponse(f"/categories?m={msg}", status_code=303)

@router.get("/categories/new")
def category_new_page(request: Request, db: DbDep, user: AdminDep):
    return render(request, "categories/form.html", user=user, cat=None, form={})

@router.post("/categories/new")
async def category_create(request: Request, db: DbDep, user: AdminDep):
    return _save(request, db, dict(await request.form()))

@router.get("/categories/{category_id}/edit")
def category_edit_page(category_id: int, request: Request, db: DbDep, user: AdminDep):
    cat = get_category(db, category_id)
    return render(request, "categories/form.html", user=user, cat=cat,
                  form={"name": cat.name, "description": cat.description or ""})

@router.post("/categories/{category_id}/edit")
async def category_update(category_id: int, request: Request, db: DbDep, user: AdminDep):
    cat = get_category(db, category_id)
    return _save(request, db, dict(await request.form()), cat=cat)

@router.post("/categories/{category_id}/delete")
def category_delete(category_id: int, db: DbDep, user: AdminDep):
    cat = get_category(db, category_id)
    db.execute(update(models.Book).where(models.Book.category_id == cat.id).values(category_id=None))
    db.delete(cat)
    db.commit()
    return RedirectResponse("/categories?m=category_deleted", status_code=303)