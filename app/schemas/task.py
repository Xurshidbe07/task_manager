"""Task schemas."""

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import TaskStatus


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    status: TaskStatus = TaskStatus.TODO


class TaskUpdate(BaseModel):
    """Barcha maydonlar ixtiyoriy — faqat yuborilganlari o'zgaradi."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    status: TaskStatus | None = None


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    status: TaskStatus
    user_id: int


class TaskList(BaseModel):
    """Ro'yxat javobi: sahifa + filtrdan keyingi umumiy son."""

    items: list[TaskRead]
    total: int
    limit: int
    offset: int


class TaskStats(BaseModel):
    total: int
    todo: int
    in_progress: int
    done: int
