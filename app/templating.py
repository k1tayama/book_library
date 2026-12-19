from pathlib import Path
from fastapi import Request
from fastapi.templating import Jinja2Templates
from .models import ROLES, STATUSES

BASE_DIR = Path(__file__).resolve().parents[1]
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

FLASH_MESSAGES = {
    "book_created": ("success", "Книга добавлена в библиотеку"),
    "book_updated": ("success", "Изменения сохранены"),
    "book_deleted": ("success", "Книга удалена"),
    "category_created": ("success", "Категория создана"),
    "category_updated": ("success", "Категория обновлена"),
    "category_deleted": ("success", "Категория удалена, книги остались без категории"),
    "review_added": ("success", "Отзыв опубликован"),
    "logged_out": ("success", "Вы вышли из аккаунта"),
    "review_invalid": ("error", "Отзыв не принят: оценка 1–5, текст от 10 до 2000 символов"),
    "review_exists": ("error", "Вы уже оставляли отзыв на эту книгу"),
}
templates.env.globals.update(STATUSES=STATUSES, ROLES=ROLES, FLASH_MESSAGES=FLASH_MESSAGES)

def render(request: Request, name: str, status_code: int = 200, **ctx):
    return templates.TemplateResponse(request=request, name=name, context=ctx, status_code=status_code)