import csv
import io
from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import Response
from pydantic import ValidationError
from sqlalchemy import func, select
from .. import models
from ..dependencies import DbDep, UserDep
from ..schemas import BookRowIn, apply_progress_rules, errors_ru
from ..templating import render

router = APIRouter()
MAX_SIZE = 1_000_000
MAX_ROWS = 300

SAMPLE_CSV = (
    "title,author,year,category,status,pages_total,pages_read\n"
    "Мастер и Маргарита,Михаил Булгаков,1967,Классика,reading,480,120\n"
    "Солярис,Станислав Лем,1961,Фантастика,finished,224,224\n"
    "Чистый код,Роберт Мартин,2008,Наука,planned,464,0\n"
)

@router.get("/import")
def import_page(request: Request, user: UserDep):
    return render(request, "import.html", user=user)

@router.get("/import/sample")
def import_sample():
    return Response(SAMPLE_CSV, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="sample_books.csv"'})

@router.post("/import")
async def import_books(request: Request, db: DbDep, user: UserDep, file: UploadFile = File(...)):
    raw = await file.read()
    if len(raw) > MAX_SIZE:
        return render(request, "import.html", user=user,
                      errors=["Файл больше 1 МБ"], status_code=422)
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = raw.decode("cp1251")
        except UnicodeDecodeError:
            return render(request, "import.html", user=user,
                          errors=["Не удалось прочитать файл: сохраните его как CSV (UTF-8)"],
                          status_code=422)
    if not text.strip():
        return render(request, "import.html", user=user, errors=["Файл пуст"], status_code=422)
    delimiter = ";" if ";" in text.splitlines()[0] else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    fields = {(f or "").strip().lower() for f in (reader.fieldnames or [])}
    if not {"title", "author"}.issubset(fields):
        return render(request, "import.html", user=user,
                      errors=["В файле обязательны колонки title и author"], status_code=422)
    rows = list(reader)
    errors, imported = [], 0
    if len(rows) > MAX_ROWS:
        errors.append(f"Обрабатываются только первые {MAX_ROWS} строк из {len(rows)}")
    for i, row in enumerate(rows[:MAX_ROWS], start=2):
        row = {(k or "").strip().lower(): (v.strip() if isinstance(v, str) else v)
               for k, v in row.items()}
        try:
            data = apply_progress_rules(BookRowIn.model_validate(row))
        except ValidationError as e:
            errors.append(f"Строка {i}: " + "; ".join(errors_ru(e)))
            continue
        cat_id = None
        if data.category:
            name = data.category.strip()[:60]
            cat = db.scalar(select(models.Category).where(func.lower(models.Category.name) == name.lower()))
            if not cat:
                cat = models.Category(name=name)
                db.add(cat)
                db.flush()
            cat_id = cat.id
        db.add(models.Book(title=data.title, author=data.author, year=data.year,
                           status=data.status, pages_total=data.pages_total,
                           pages_read=data.pages_read, description=data.description,
                           category_id=cat_id, user_id=user.id))
        imported += 1
    db.commit()
    return render(request, "import.html", user=user, imported=imported,
                  errors=errors, filename=file.filename)