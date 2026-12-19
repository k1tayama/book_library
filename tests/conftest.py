import os

os.environ["DATABASE_URL"] = "sqlite://"

import pytest
from fastapi.testclient import TestClient
from app import models
from app.database import Base, SessionLocal, engine
from app.main import app
from app.security import hash_password

@pytest.fixture()
def client():
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(bind=engine)

def make_user(username, role="reader", password="pass123"):
    db = SessionLocal()
    user = models.User(username=username, email=f"{username}@example.com",
                       password_hash=hash_password(password), role=role)
    db.add(user)
    db.commit()
    db.close()
    return user

@pytest.fixture()
def user_client(client):
    r = client.post("/register", data={"username": "tester", "email": "tester@example.com",
                                       "password": "secret1", "password2": "secret1"},
                    follow_redirects=False)
    assert r.status_code == 303
    return client

@pytest.fixture()
def admin_client(client):
    make_user("boss", role="admin")
    client.post("/login", data={"username": "boss", "password": "pass123"}, follow_redirects=False)
    return client

def get_book_id(title):
    db = SessionLocal()
    book = db.query(models.Book).filter_by(title=title).one()
    bid = book.id
    db.close()
    return bid