import re
from datetime import date
from typing import Annotated, Literal, Self
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, model_validator
from app.schemas import Input, UTCDateTime

Status = Literal["pending", "in_progress", "completed"]
Priority = Literal["low", "medium", "high"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Description = Annotated[str, StringConstraints(max_length=2000)]


def parse_date(value):
    if not isinstance(value, str) or re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
        raise ValueError("Ожидается дата YYYY-MM-DD")
    return date.fromisoformat(value)


DueDate = Annotated[date, BeforeValidator(parse_date)]


class TaskCreate(Input):
    title: Title
    description: Description | None = None
    status: Status = "pending"
    priority: Priority = "medium"
    due_date: DueDate | None = None


class TaskUpdate(Input):
    # The internal defaults represent omission: explicit null still fails
    # validation for title, status and priority.
    title: Title = Field(default_factory=lambda: None)
    description: Description | None = None
    status: Status = Field(default_factory=lambda: None)
    priority: Priority = Field(default_factory=lambda: None)
    due_date: DueDate | None = None

    @model_validator(mode="after")
    def require_field(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Укажите хотя бы одно изменяемое поле")
        return self


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    title: str
    description: str | None
    status: Status
    priority: Priority
    due_date: date | None
    created_at: UTCDateTime
    updated_at: UTCDateTime


class TaskList(BaseModel):
    items: list[TaskResponse]
    total: int
    limit: int
    offset: int


class TaskQuery(Input):
    status: Status | None = None
    priority: Priority | None = None
    search: Title | None = None
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)
