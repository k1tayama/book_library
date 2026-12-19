# Личная библиотека

Учёт книг, прогресса чтения, категорий и отзывов.

## Запуск
1. Установить PostgreSQL, пароль пользователя `postgres` указать в `.env`
2. `python -m venv .venv` -> `.venv\Scripts\activate` (Windows) / `source .venv/bin/activate` (Linux/macOS)
3. `python -m pip install -r requirements.txt`
4. Создать файл `.env`, в переменной `DATABASE_URL` указать пароль (postgresql+psycopg2://postgres:EXAMPLE@localhost:5432/book_library)
5. `python seed.py` - создаст БД `book_library`, таблицы и демо-данные
6. `uvicorn app.main:app --reload` - Далее переход на http://127.0.0.1:8000

Аккаунты: `admin/admin123` (админ), `reader/reader123`, `anna/anna123`
Тесты: `pytest -v` (идут на SQLite)

Шрифты уже лежат в `static/fonts/`. Скрипт `get_fonts.py` нужен только для их повторной загрузки/обновления (требует интернет)