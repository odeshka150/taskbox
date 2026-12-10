from argon2 import PasswordHasher
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.users.models import User

password_hasher = PasswordHasher()


def by_name(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username))


def save_user(db: Session, user: User) -> User:
    username = user.username
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if by_name(db, username) is not None:
            raise HTTPException(409, "Имя пользователя уже занято") from None
        raise
    return user


def register(db: Session, username: str, password: str) -> User:
    if by_name(db, username):
        raise HTTPException(409, "Имя пользователя уже занято")
    return save_user(db, User(username=username, password_hash=password_hasher.hash(password)))


def rename(db: Session, user: User, username: str) -> User:
    if username != user.username:
        if by_name(db, username) is not None:
            raise HTTPException(409, "Имя пользователя уже занято")
        user.username = username
        return save_user(db, user)
    return user
