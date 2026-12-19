from fastapi.testclient import TestClient
from app import models
from app.database import SessionLocal
from app.main import app
from tests.conftest import get_book_id, make_user

BOOK_FORM = {"title": "Тестовая книга", "author": "Автор", "year": "2000",
             "status": "planned", "pages_total": "100", "pages_read": "0",
             "category_id": "", "description": ""}

def test_register_and_login(client):
    r = client.post("/register", data={"username": "newuser", "email": "n@example.com",
                                       "password": "secret1", "password2": "secret1"},
                    follow_redirects=False)
    assert r.status_code == 303
    assert client.cookies.get("session_id")
    assert client.get("/books").status_code == 200

def test_login_wrong_password(client):
    make_user("bob")
    r = client.post("/login", data={"username": "bob", "password": "wrong"})
    assert r.status_code == 422
    assert "Неверный логин или пароль" in r.text

def test_unauthenticated_redirect(client):
    r = client.get("/books", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"].startswith("/login")

def test_book_crud_full(user_client):
    r = user_client.post("/books/new", data=BOOK_FORM, follow_redirects=False)
    assert r.status_code == 303
    bid = get_book_id("Тестовая книга")
    assert user_client.get(f"/books/{bid}").status_code == 200
    edited = dict(BOOK_FORM, title="Новое название", status="finished", pages_read="100")
    assert user_client.post(f"/books/{bid}/edit", data=edited, follow_redirects=False).status_code == 303
    db = SessionLocal()
    book = db.get(models.Book, bid)
    assert book.title == "Новое название" and book.status == "finished"
    db.close()
    assert user_client.post(f"/books/{bid}/delete", follow_redirects=False).status_code == 303
    assert user_client.get(f"/books/{bid}").status_code == 404

def test_book_validation_bad_year(user_client):
    r = user_client.post("/books/new", data=dict(BOOK_FORM, year="3000"))
    assert r.status_code == 422
    assert "Год" in r.text
    db = SessionLocal()
    assert db.query(models.Book).count() == 0
    db.close()

def test_reader_cannot_manage_categories(user_client):
    r = user_client.get("/categories/new")
    assert r.status_code == 403
    assert "администратору" in r.text

def test_admin_creates_category(admin_client):
    r = admin_client.post("/categories/new", data={"name": "Поэзия", "description": ""},
                          follow_redirects=False)
    assert r.status_code == 303
    assert "Поэзия" in admin_client.get("/categories").text

def test_api_progress_updates_status(user_client):
    user_client.post("/books/new", data=BOOK_FORM, follow_redirects=False)
    bid = get_book_id("Тестовая книга")
    r = user_client.post(f"/api/books/{bid}/progress", json={"pages_read": 50})
    assert r.status_code == 200
    assert r.json()["status"] == "reading" and r.json()["percent"] == 50
    r = user_client.post(f"/api/books/{bid}/progress", json={"pages_read": 100})
    assert r.json()["status"] == "finished" and r.json()["percent"] == 100
    r = user_client.post(f"/api/books/{bid}/progress", json={"pages_read": 500})
    assert r.status_code == 422

def test_csv_import(user_client):
    content = ("title,author,year,category,status,pages_total,pages_read\n"
               "Книга 1,Автор 1,2000,Классика,planned,100,0\n"
               "Книга 2,Автор 2,abc,Классика,planned,100,0\n")
    r = user_client.post("/import", files={"file": ("books.csv", content.encode("utf-8"), "text/csv")})
    assert r.status_code == 200
    assert "Импортировано книг: 1" in r.text
    assert "Строка 3" in r.text  # отчёт об ошибочной строке
    db = SessionLocal()
    assert db.query(models.Book).count() == 1
    assert db.query(models.Category).filter_by(name="Классика").count() == 1
    db.close()

def test_session_survives_restart(client):
    client.post("/register", data={"username": "persist", "email": "p@example.com",
                                   "password": "secret1", "password2": "secret1"},
                follow_redirects=False)
    token = client.cookies.get("session_id")
    assert token
    with TestClient(app) as fresh:
        fresh.cookies.set("session_id", token)
        assert fresh.get("/books").status_code == 200

def test_review_add_and_delete(user_client):
    user_client.post("/books/new", data=BOOK_FORM, follow_redirects=False)
    bid = get_book_id("Тестовая книга")
    text = "Отличная книга, всем советую прочитать!"
    r = user_client.post(f"/books/{bid}/reviews", data={"rating": "5", "text": text},
                         follow_redirects=False)
    assert r.status_code == 303
    assert text in user_client.get(f"/books/{bid}").text
    db = SessionLocal()
    rid = db.query(models.Review).filter_by(book_id=bid).one().id
    db.close()
    assert user_client.delete(f"/api/reviews/{rid}").status_code == 200
    assert text not in user_client.get(f"/books/{bid}").text