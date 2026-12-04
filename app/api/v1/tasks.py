"""Task CRUD endpoints."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.enums import Role, TaskStatus
from app.models.task import Task
from app.models.user import User
from app.schemas.task import TaskCreate, TaskList, TaskRead, TaskStats, TaskUpdate

router = APIRouter()

SortField = Literal["id", "-id", "title", "-title", "status", "-status"]

_SORT_COLUMNS = {"id": Task.id, "title": Task.title, "status": Task.status}


async def _get_task_or_404(task_id: int, user: User, db: AsyncSession) -> Task:
    """Vazifani qaytaradi yoki 404 beradi.

    Boshqa foydalanuvchining vazifasi ham "topilmadi" bo'lib qaytadi:
    aks holda ID'larni sanab, qaysi vazifa mavjudligini aniqlash mumkin bo'lardi.
    """
    task = await db.get(Task, task_id)
    if task is None or (task.user_id != user.id and user.role != Role.ADMIN):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vazifa topilmadi")
    return task


@router.post(
    "",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
    summary="Vazifa yaratish",
)
async def create_task(
    data: TaskCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Task:
    task = Task(
        title=data.title.strip(),
        description=data.description,
        status=data.status,
        user_id=user.id,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


@router.get(
    "/stats",
    response_model=TaskStats,
    summary="Status bo'yicha statistika",
    description="Admin barcha vazifalar bo'yicha, oddiy foydalanuvchi faqat o'zinikini ko'radi.",
)
async def task_stats(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TaskStats:
    stmt = select(Task.status, func.count()).group_by(Task.status)
    if user.role != Role.ADMIN:
        stmt = stmt.where(Task.user_id == user.id)

    counts = dict.fromkeys((s.value for s in TaskStatus), 0)
    for value, count in (await db.execute(stmt)).all():
        counts[value] = count

    return TaskStats(
        total=sum(counts.values()),
        todo=counts[TaskStatus.TODO.value],
        in_progress=counts[TaskStatus.IN_PROGRESS.value],
        done=counts[TaskStatus.DONE.value],
    )


@router.get(
    "",
    response_model=TaskList,
    summary="Vazifalar ro'yxati",
    description=(
        "Foydalanuvchi faqat o'z vazifalarini ko'radi. Admin `owner_id` bilan "
        "filtrlab, boshqalarning vazifalarini ham ko'rishi mumkin."
    ),
)
async def list_tasks(
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(
        default=None, max_length=100, description="Sarlavha/izohdan qidirish"
    ),
    owner_id: int | None = Query(default=None, description="Faqat admin uchun"),
    sort: SortField = Query(default="-id"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TaskList:
    stmt = select(Task)

    if user.role != Role.ADMIN:
        # Oddiy foydalanuvchi uchun owner_id e'tiborsiz qoldiriladi.
        stmt = stmt.where(Task.user_id == user.id)
    elif owner_id is not None:
        stmt = stmt.where(Task.user_id == owner_id)

    if status_filter is not None:
        stmt = stmt.where(Task.status == status_filter)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(or_(Task.title.ilike(pattern), Task.description.ilike(pattern)))

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    column = _SORT_COLUMNS[sort.lstrip("-")]
    ordered = column.desc() if sort.startswith("-") else column
    stmt = stmt.order_by(ordered).limit(limit).offset(offset)

    items = list((await db.scalars(stmt)).all())
    return TaskList(items=items, total=total, limit=limit, offset=offset)


@router.get(
    "/{task_id}",
    response_model=TaskRead,
    summary="Bitta vazifa",
    responses={404: {"description": "Vazifa topilmadi yoki ruxsat yo'q"}},
)
async def get_task(
    task_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Task:
    return await _get_task_or_404(task_id, user, db)


@router.patch(
    "/{task_id}",
    response_model=TaskRead,
    summary="Vazifani qismiy yangilash",
    responses={404: {"description": "Vazifa topilmadi yoki ruxsat yo'q"}},
)
async def update_task(
    task_id: int,
    data: TaskUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Task:
    task = await _get_task_or_404(task_id, user, db)

    # exclude_unset: yuborilmagan maydonlarga tegmaymiz.
    updates = data.model_dump(exclude_unset=True)

    # `null` yuborish faqat description uchun mantiqiy.
    for field in ("title", "status"):
        if field in updates and updates[field] is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"`{field}` null bo'lishi mumkin emas",
            )

    if "title" in updates:
        updates["title"] = updates["title"].strip()

    for field, value in updates.items():
        setattr(task, field, value)

    await db.commit()
    await db.refresh(task)
    return task


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Vazifani o'chirish",
    responses={404: {"description": "Vazifa topilmadi yoki ruxsat yo'q"}},
)
async def delete_task(
    task_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    task = await _get_task_or_404(task_id, user, db)
    await db.delete(task)
    await db.commit()
