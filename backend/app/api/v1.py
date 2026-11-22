from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import conflict
from app.models import DailyPlan, FocusSession, LegacyDailyStat, ReviewLog, Task, VocabularyCard
from app.schemas import (
    CardCreate,
    CardPatch,
    FocusCreate,
    PlanCreate,
    PomodoroBackup,
    Reschedule,
    ReviewCreate,
    SettingsPatch,
    ShiguangBackup,
    TaskCreate,
    TaskPatch,
)
from app.services import focus, imports, memory, planning, reports
from app.services.common import idempotent, local_day, owned, record_view, user

router = APIRouter(prefix="/api/v1")


def database(request: Request):
    with Session(request.app.state.engine, expire_on_commit=False) as db, db.begin():
        focus.settle_active(db, request.app.state.clock())
        yield db


def current_time(request: Request):
    return request.app.state.clock()


DB = Annotated[Session, Depends(database, scope="function")]
Now = Annotated[int, Depends(current_time)]
Key = Annotated[str | None, Header(alias="Idempotency-Key", max_length=200)]
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0)]


def paged(db, statement, limit, offset, view=record_view):
    total = db.scalar(select(func.count()).select_from(statement.order_by(None).subquery()))
    return {
        "items": [view(item) for item in db.scalars(statement.limit(limit).offset(offset))],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/settings", tags=["settings"])
def get_settings(db: DB):
    return record_view(user(db))


@router.patch("/settings", tags=["settings"])
def patch_settings(data: SettingsPatch, db: DB):
    profile = user(db)
    values = data.model_dump(exclude_unset=True)
    if values.get("timezone", profile.timezone) != profile.timezone:
        # Prevent changing past daily attribution after records exist.
        if any(
            db.scalar(select(model.id).limit(1))
            for model in [DailyPlan, FocusSession, ReviewLog, LegacyDailyStat]
        ):
            conflict("TIMEZONE_LOCKED", "已有学习记录，时区调整需要单独的数据迁移。")
    for name, value in values.items():
        setattr(profile, name, value)
    db.flush()
    return record_view(profile)


@router.post("/tasks", status_code=201, tags=["planning"])
def create_task(data: TaskCreate, db: DB, at: Now, key: Key = None):
    return idempotent(
        db,
        "create_task",
        key,
        data.model_dump(mode="json"),
        at,
        lambda: planning.create_task(db, data, at),
    )


@router.get("/tasks", tags=["planning"])
def list_tasks(
    db: DB,
    kind: Literal["goal", "phase", "task"] | None = None,
    parent_id: int | None = None,
    status: Literal["todo", "in_progress", "done"] | None = None,
    include_archived: bool = False,
    limit: Limit = 50,
    offset: Offset = 0,
):
    statement = select(Task).where(Task.user_id == 1)
    if kind:
        statement = statement.where(Task.kind == kind)
    if parent_id is not None:
        statement = statement.where(Task.parent_id == parent_id)
    if status and kind == "task":
        statement = statement.where(Task.status == status)
    if not include_archived:
        archived_ids = set(db.scalars(select(Task.id).where(Task.archived_at.is_not(None))))
        all_tasks = list(db.scalars(select(Task)))
        for _ in range(2):
            archived_ids.update(t.id for t in all_tasks if t.parent_id in archived_ids)
        statement = statement.where(Task.id.not_in(archived_ids))
    if status and kind != "task":
        items = [
            planning.task_view(db, row)
            for row in db.scalars(statement.order_by(Task.sort_order, Task.id))
        ]
        items = [row for row in items if row["status"] == status]
        return {
            "items": items[offset : offset + limit],
            "total": len(items),
            "limit": limit,
            "offset": offset,
        }
    return paged(
        db,
        statement.order_by(Task.sort_order, Task.id),
        limit,
        offset,
        lambda task: planning.task_view(db, task),
    )


@router.get("/tasks/{task_id}", tags=["planning"])
def get_task(task_id: int, db: DB):
    return planning.task_view(db, owned(db, Task, task_id))


@router.patch("/tasks/{task_id}", tags=["planning"])
def patch_task(task_id: int, data: TaskPatch, db: DB, at: Now):
    return planning.patch_task(db, task_id, data, at)


@router.post("/plans", status_code=201, tags=["planning"])
def create_plan(data: PlanCreate, db: DB, at: Now, key: Key = None):
    return idempotent(
        db,
        "create_plan",
        key,
        data.model_dump(mode="json"),
        at,
        lambda: planning.create_plan(db, data, at),
    )


@router.get("/plans", tags=["planning"])
def list_plans(
    db: DB,
    at: Now,
    day: Annotated[date | None, Query(alias="date")] = None,
    limit: Limit = 50,
    offset: Offset = 0,
):
    selected = day or local_day(at, user(db).timezone)
    return paged(
        db,
        select(DailyPlan)
        .where(DailyPlan.user_id == 1, DailyPlan.plan_date == selected.isoformat())
        .order_by(DailyPlan.id),
        limit,
        offset,
        lambda plan: planning.plan_view(db, plan, at),
    )


@router.post("/plans/{plan_id}/reschedule", tags=["planning"])
def reschedule(plan_id: int, data: Reschedule, db: DB, at: Now, key: Key = None):
    return idempotent(
        db,
        f"reschedule:{plan_id}",
        key,
        data.model_dump(mode="json"),
        at,
        lambda: planning.change_plan(db, plan_id, at, data.plan_date),
    )


@router.post("/plans/{plan_id}/cancel", tags=["planning"])
def cancel_plan(plan_id: int, db: DB, at: Now, key: Key = None):
    return idempotent(
        db, f"cancel:{plan_id}", key, {}, at, lambda: planning.change_plan(db, plan_id, at)
    )


@router.post("/focus-sessions", status_code=201, tags=["focus"])
def start_focus(data: FocusCreate, db: DB, at: Now, key: Key = None):
    return idempotent(
        db, "start_focus", key, data.model_dump(mode="json"), at, lambda: focus.start(db, data, at)
    )


@router.get("/focus-sessions/active", tags=["focus"])
def active_focus(db: DB, at: Now):
    current = db.scalar(
        select(FocusSession).where(
            FocusSession.user_id == 1, FocusSession.status.in_(["running", "paused"])
        )
    )
    return {"session": focus.session_view(db, current, at) if current else None, "server_time": at}


@router.get("/focus-sessions", tags=["focus"])
def list_focus(db: DB, at: Now, task_id: int | None = None, limit: Limit = 50, offset: Offset = 0):
    statement = select(FocusSession).where(FocusSession.user_id == 1)
    if task_id is not None:
        statement = statement.where(FocusSession.task_id == task_id)
    return paged(
        db,
        statement.order_by(FocusSession.started_at.desc(), FocusSession.id.desc()),
        limit,
        offset,
        lambda session: focus.session_view(db, session, at),
    )


@router.get("/focus-sessions/{session_id}", tags=["focus"])
def get_focus(session_id: int, db: DB, at: Now):
    return focus.session_view(db, owned(db, FocusSession, session_id), at)


@router.post("/focus-sessions/{session_id}/{action}", tags=["focus"])
def focus_action(
    session_id: int,
    action: Literal["pause", "resume", "complete", "interrupt"],
    db: DB,
    at: Now,
    key: Key = None,
):
    return idempotent(
        db,
        f"focus:{session_id}:{action}",
        key,
        {},
        at,
        lambda: focus.transition(db, session_id, action, at),
    )


@router.post("/vocabulary", status_code=201, tags=["memory"])
def create_card(data: CardCreate, db: DB, at: Now, key: Key = None):
    return idempotent(
        db,
        "create_card",
        key,
        data.model_dump(mode="json"),
        at,
        lambda: memory.create_card(db, data, at),
    )


@router.get("/vocabulary", tags=["memory"])
def list_cards(
    db: DB, q: Annotated[str, Query(max_length=200)] = "", limit: Limit = 50, offset: Offset = 0
):
    statement = select(VocabularyCard).where(VocabularyCard.user_id == 1)
    if q:
        statement = statement.where(VocabularyCard.word.contains(q, autoescape=True))
    return paged(db, statement.order_by(VocabularyCard.id), limit, offset)


@router.patch("/vocabulary/{card_id}", tags=["memory"])
def patch_card(card_id: int, data: CardPatch, db: DB):
    return memory.patch_card(db, card_id, data)


@router.get("/reviews/due", tags=["memory"])
def due_cards(db: DB, at: Now, limit: Limit = 20, offset: Offset = 0):
    return paged(
        db,
        select(VocabularyCard)
        .where(VocabularyCard.user_id == 1, VocabularyCard.due_at <= at)
        .order_by(VocabularyCard.due_at, VocabularyCard.id),
        limit,
        offset,
    )


@router.post("/reviews", status_code=201, tags=["memory"])
def submit_review(data: ReviewCreate, db: DB, at: Now, key: Key = None):
    return idempotent(
        db,
        "submit_review",
        key,
        data.model_dump(mode="json"),
        at,
        lambda: memory.review(db, data, at),
    )


@router.get("/reviews/mistakes", tags=["memory"])
def get_mistakes(db: DB, ever_failed: bool = False, limit: Limit = 50, offset: Offset = 0):
    items = memory.mistakes(db, ever_failed)
    return {
        "items": items[offset : offset + limit],
        "total": len(items),
        "limit": limit,
        "offset": offset,
    }


@router.get("/reports/daily", tags=["reports"])
def daily_report(db: DB, at: Now, day: Annotated[date | None, Query(alias="date")] = None):
    return reports.daily(db, day or local_day(at, user(db).timezone), at)


@router.get("/reports/weekly", tags=["reports"])
def weekly_report(db: DB, at: Now, week_start: date | None = None):
    selected = week_start or local_day(at, user(db).timezone)
    from datetime import timedelta

    if week_start is None:
        selected -= timedelta(days=selected.weekday())
    return reports.weekly(db, selected, at)


@router.post("/imports/shiguang", status_code=201, tags=["migration"])
def import_shiguang(data: ShiguangBackup, db: DB, at: Now, key: Key = None):
    return idempotent(
        db,
        "import_shiguang",
        key,
        data.model_dump(mode="json"),
        at,
        lambda: imports.shiguang(db, data, at),
    )


@router.post("/imports/pomodoro", status_code=201, tags=["migration"])
def import_pomodoro(data: PomodoroBackup, db: DB, at: Now, key: Key = None):
    return idempotent(
        db,
        "import_pomodoro",
        key,
        data.model_dump(mode="json"),
        at,
        lambda: imports.pomodoro(db, data, at),
    )
