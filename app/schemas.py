from pydantic import BaseModel, EmailStr, Field, ValidationError, field_validator, model_validator
from typing import Literal

Status = Literal["planned", "reading", "finished"]

def _empty_none(v):
    return None if v in ("",) else v

def _empty_zero(v):
    return 0 if v in (None, "") else v

class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern=r"^[a-zA-Z0-9_]+$")
    email: EmailStr
    password: str = Field(min_length=6, max_length=100)
    password2: str

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.password2:
            raise ValueError("Пароли не совпадают")
        return self

class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=30)
    password: str = Field(min_length=1, max_length=100)


class BookIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    author: str = Field(min_length=1, max_length=120)
    year: int | None = Field(default=None, ge=0, le=2100)
    status: Status = "planned"
    pages_total: int = Field(default=0, ge=0, le=20000)
    pages_read: int = Field(default=0, ge=0, le=20000)
    category_id: int | None = None
    description: str | None = Field(default=None, max_length=5000)
    _norm_opt = field_validator("year", "category_id", "description", mode="before")(_empty_none)
    _norm_pages = field_validator("pages_total", "pages_read", mode="before")(_empty_zero)

    @field_validator("status", mode="before")
    @classmethod
    def norm_status(cls, v):
        return "planned" if v in (None, "") else v

    @field_validator("title", "author")
    @classmethod
    def not_blank(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("поле не может быть пустым")
        return v

    @model_validator(mode="after")
    def pages_consistent(self):
        if self.pages_total > 0 and self.pages_read > self.pages_total:
            raise ValueError("Прочитано страниц больше, чем всего в книге")
        if self.pages_total == 0 and self.pages_read > 0:
            raise ValueError("Сначала укажите общее число страниц")
        return self


class BookRowIn(BookIn):
    category: str | None = None
    _norm_cat = field_validator("category", mode="before")(_empty_none)


def apply_progress_rules(data: BookIn) -> BookIn:
    if data.pages_total > 0:
        if data.status == "finished":
            data.pages_read = data.pages_total
        elif data.pages_read >= data.pages_total:
            data.status = "finished"
        elif data.pages_read > 0 and data.status == "planned":
            data.status = "reading"
        elif data.pages_read == 0 and data.status == "reading":
            data.status = "planned"
    return data

class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    text: str = Field(min_length=10, max_length=2000)

    @field_validator("text")
    @classmethod
    def not_blank(cls, v):
        v = v.strip()
        if len(v) < 10:
            raise ValueError("отзыв должен содержать минимум 10 символов")
        return v

class CategoryIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    description: str | None = Field(default=None, max_length=300)
    _norm = field_validator("description", mode="before")(_empty_none)

    @field_validator("name")
    @classmethod
    def not_blank(cls, v):
        v = v.strip()
        if len(v) < 2:
            raise ValueError("название слишком короткое")
        return v

class ProgressIn(BaseModel):
    pages_read: int = Field(ge=0, le=20000)

class StatusIn(BaseModel):
    status: Status

FIELD_RU = {
    "title": "Название", "author": "Автор", "year": "Год",
    "pages_total": "Всего страниц", "pages_read": "Прочитано страниц",
    "username": "Логин", "email": "Email", "password": "Пароль",
    "password2": "Повтор пароля", "category_id": "Категория",
    "name": "Название", "text": "Текст", "rating": "Оценка",
    "description": "Описание", "status": "Статус", "category": "Категория",
}

def errors_ru(exc: ValidationError):
    """Перевод ошибок pydantic в понятные русские сообщения."""
    out = []
    for e in exc.errors():
        field = str(e["loc"][-1]) if e["loc"] else ""
        t, msg, ctx = e["type"], e["msg"], e.get("ctx", {})
        if t == "value_error":
            text = "некорректный email" if field == "email" else msg.replace("Value error, ", "")
        elif t == "missing":
            text = "обязательное поле"
        elif t == "string_too_short":
            text = f"минимум {ctx.get('min_length')} символов"
        elif t == "string_too_long":
            text = f"максимум {ctx.get('max_length')} символов"
        elif t == "string_pattern_mismatch":
            text = "только латинские буквы, цифры и знак подчёркивания"
        elif t == "greater_than_equal":
            text = f"должно быть не меньше {ctx.get('ge')}"
        elif t == "less_than_equal":
            text = f"должно быть не больше {ctx.get('le')}"
        elif t in ("int_parsing", "int_type"):
            text = "введите целое число"
        elif t == "string_type":
            text = "обязательное текстовое поле"
        elif t == "literal_error":
            text = "недопустимое значение"
        else:
            text = msg
        label = FIELD_RU.get(field, "")
        out.append(f"{label}: {text}" if label else text)
    return out