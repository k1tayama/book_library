from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from pydantic import ValidationError
from sqlalchemy import select
from .. import models
from ..dependencies import DbDep, UserDep
from ..exceptions import AccessDeniedError, NotFoundError
from ..schemas import ReviewIn
from .books import check_access, get_book

router = APIRouter()

@router.post("/books/{book_id}/reviews")
async def add_review(book_id: int, request: Request, db: DbDep, user: UserDep):
    book = get_book(db, book_id)
    check_access(book, user)
    form = dict(await request.form())
    try:
        data = ReviewIn.model_validate(form)
    except ValidationError:
        return RedirectResponse(f"/books/{book_id}?m=review_invalid", status_code=303)
    exists = db.scalar(select(models.Review).where(
        models.Review.book_id == book.id, models.Review.user_id == user.id))
    if exists:
        return RedirectResponse(f"/books/{book_id}?m=review_exists", status_code=303)
    db.add(models.Review(book_id=book.id, user_id=user.id, rating=data.rating, text=data.text))
    db.commit()
    return RedirectResponse(f"/books/{book_id}?m=review_added", status_code=303)

@router.delete("/api/reviews/{review_id}")
def delete_review(review_id: int, db: DbDep, user: UserDep):
    review = db.get(models.Review, review_id)
    if not review:
        raise NotFoundError("Отзыв не найден")
    if review.user_id != user.id and user.role != "admin":
        raise AccessDeniedError("Можно удалять только свои отзывы")
    db.delete(review)
    db.commit()
    return {"ok": True}