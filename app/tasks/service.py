from datetime import timedelta
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.database import utc_now
from app.tasks.models import Task
from app.tasks.schemas import TaskCreate, TaskQuery, TaskUpdate


def create(db: Session, user_id: int, data: TaskCreate) -> Task:
    now = utc_now()
    task = Task(user_id=user_id, created_at=now, updated_at=now, **data.model_dump())
    db.add(task)
    db.commit()
    return task


def owned(db: Session, user_id: int, task_id: int) -> Task:
    task = db.scalar(select(Task).where(Task.id == task_id, Task.user_id == user_id))
    if task is None:
        raise HTTPException(404, "Задача не найдена")
    return task


def update(db: Session, task: Task, data: TaskUpdate) -> Task:
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(task, key, value)
    task.updated_at = max(utc_now(), task.updated_at + timedelta(microseconds=1))
    db.commit()
    return task


def delete(db: Session, task: Task) -> None:
    db.delete(task)
    db.commit()


def list_tasks(db: Session, user_id: int, query: TaskQuery) -> dict:
    where = [Task.user_id == user_id]
    if query.status is not None:
        where.append(Task.status == query.status)
    if query.priority is not None:
        where.append(Task.priority == query.priority)
    if query.search is not None:
        where.append(Task.title.contains(query.search, autoescape=True))
    total = db.scalar(select(func.count()).select_from(Task).where(*where))
    items = []
    if query.offset < total:
        items = list(db.scalars(select(Task).where(*where).order_by(Task.id.desc())
                               .offset(query.offset).limit(query.limit)))
    return {"items": items, "total": total, "limit": query.limit, "offset": query.offset}
