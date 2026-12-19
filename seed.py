from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from app.config import DATABASE_URL
from app.database import Base, SessionLocal, engine
from app import models
from app.security import hash_password


def ensure_database():
    if not DATABASE_URL.startswith("postgresql"):
        return
    url = make_url(DATABASE_URL)
    admin_engine = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        exists = conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"),
                              {"n": url.database}).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
            print(f"База «{url.database}» создана")
    admin_engine.dispose()

def run():
    ensure_database()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    for model in (models.Review, models.Book, models.UserSession, models.Category, models.User):
        db.query(model).delete()
    db.commit()

    users = {}
    for username, password, role in [("admin", "admin123", "admin"),
                                     ("reader", "reader123", "reader"),
                                     ("anna", "anna123", "reader")]:
        u = models.User(username=username, email=f"{username}@library.local",
                        password_hash=hash_password(password), role=role)
        db.add(u)
        users[username] = u
    db.flush()

    cats = {}
    for name, desc in [("Фантастика", "Далёкие миры и технологии"),
                       ("Классика", "Проверенная временем литература"),
                       ("Детектив", "Расследования и загадки"),
                       ("Нон-фикшн", "Документальная и научно-популярная"),
                       ("Поэзия", "Стихи и поэмы"),
                       ("Наука", "Наука и программирование")]:
        c = models.Category(name=name, description=desc)
        db.add(c)
        cats[name] = c
    db.flush()

    books_data = [
        ("reader", "Мастер и Маргарита", "Михаил Булгаков", 1967, "Классика", "reading", 480, 210,
         "Роман о дьяволе, любви и рукописях в Москве 1930-х."),
        ("reader", "Солярис", "Станислав Лем", 1961, "Фантастика", "finished", 224, 224,
         "Контакт с разумным океаном — и с собственным сознанием."),
        ("reader", "1984", "Джордж Оруэлл", 1949, "Фантастика", "finished", 320, 320, None),
        ("reader", "Преступление и наказание", "Фёдор Достоевский", 1866, "Классика", "planned", 672, 0, None),
        ("reader", "Sapiens. Краткая история человечества", "Юваль Ной Харари", 2011, "Нон-фикшн", "reading", 520, 140, None),
        ("reader", "Приключения Шерлока Холмса", "Артур Конан Дойл", 1892, "Детектив", "finished", 416, 416, None),
        ("reader", "Краткая история времени", "Стивен Хокинг", 1988, "Наука", "planned", 232, 0, None),
        ("reader", "Стихотворения", "Александр Блок", 1905, "Поэзия", "reading", 180, 60, None),
        ("admin", "Чистый код", "Роберт Мартин", 2008, "Наука", "reading", 464, 120,
         "Создание, анализ и рефакторинг кода."),
        ("admin", "Дюна", "Фрэнк Герберт", 1965, "Фантастика", "finished", 704, 704, None),
        ("anna", "Маленький принц", "Антуан де Сент-Экзюпери", 1943, "Классика", "finished", 96, 96, None),
        ("anna", "Убийство в Восточном экспрессе", "Агата Кристи", 1934, "Детектив", "planned", 320, 0, None),
    ]
    books = {}
    for owner, title, author, year, cat, status, total, read, desc in books_data:
        b = models.Book(title=title, author=author, year=year, description=desc,
                        status=status, pages_total=total, pages_read=read,
                        category_id=cats[cat].id, user_id=users[owner].id)
        db.add(b)
        books[title] = b
    db.flush()

    reviews_data = [
        ("Солярис", "reader", 5, "Лем пишет о космосе, но на самом деле — о границах человеческого понимания. Перечитаю ещё раз."),
        ("Солярис", "admin", 4, "Сильная философская фантастика, местами тяжеловесный язык, но идеи выдающиеся."),
        ("1984", "reader", 5, "Пугающе актуально. Новояз и двоемыслие — обязательны к изучению."),
        ("Приключения Шерлока Холмса", "reader", 4, "Идеальное чтение на вечер: короткие рассказы, блестящая дедукция."),
        ("Мастер и Маргарита", "reader", 4, "Читаю на середине — главы о Понтии Пилате пока сильнее московских."),
        ("Дюна", "admin", 5, "Эпическое полотно: политика, экология, религия. Лучшая фантастика XX века."),
        ("Маленький принц", "anna", 5, "Книга, которую нужно перечитывать в каждом возрасте. Мы зорко видим лишь сердцем."),
    ]
    for title, username, rating, txt in reviews_data:
        db.add(models.Review(book_id=books[title].id, user_id=users[username].id,
                             rating=rating, text=txt))
    db.commit()
    db.close()
    print("Готово! Категорий: 6, книг: 12, отзывов: 7.")
    print("Аккаунты: admin/admin123 (админ), reader/reader123, anna/anna123")


if __name__ == "__main__":
    run()