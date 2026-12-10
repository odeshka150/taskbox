from typing import Annotated
from fastapi import APIRouter, Path, Query, Response
from app.auth.dependencies import CurrentUser, DB
from app.tasks import service
from app.tasks.schemas import TaskCreate, TaskList, TaskQuery, TaskResponse, TaskUpdate

router = APIRouter(prefix="/api/tasks", tags=["tasks"])
TaskId = Annotated[int, Path(gt=0, le=9223372036854775807)]
AUTH = {401: {"description": "Сессия недействительна"}}
SINGLE = {**AUTH, 404: {"description": "Задача не найдена"}}


@router.post("", status_code=201, response_model=TaskResponse, responses=AUTH)
def create(data: TaskCreate, user: CurrentUser, db: DB):
    return service.create(db, user.id, data)


@router.get("", response_model=TaskList, responses=AUTH)
def list_tasks(query: Annotated[TaskQuery, Query()], user: CurrentUser, db: DB):
    return service.list_tasks(db, user.id, query)


@router.get("/{task_id}", response_model=TaskResponse, responses=SINGLE)
def get(task_id: TaskId, user: CurrentUser, db: DB):
    return service.owned(db, user.id, task_id)


@router.patch("/{task_id}", response_model=TaskResponse, responses=SINGLE)
def update(task_id: TaskId, data: TaskUpdate, user: CurrentUser, db: DB):
    return service.update(db, service.owned(db, user.id, task_id), data)


@router.delete("/{task_id}", status_code=204, responses=SINGLE)
def delete(task_id: TaskId, user: CurrentUser, db: DB):
    service.delete(db, service.owned(db, user.id, task_id))
    return Response(status_code=204)
