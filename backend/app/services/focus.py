from sqlalchemy import select

from app.core.errors import conflict
from app.models import DailyPlan, FocusInterval, FocusSession
from app.services.common import local_day, owned, record_view, user
from app.services.planning import executable


def intervals(db, session_id):
    return list(
        db.scalars(
            select(FocusInterval)
            .where(FocusInterval.session_id == session_id)
            .order_by(FocusInterval.id)
        )
    )


def settle(db, session, at):
    if session.status != "running":
        return
    pieces = intervals(db, session.id)
    closed_ms = sum(p.ended_at - p.started_at for p in pieces if p.ended_at is not None)
    current = next(p for p in pieces if p.ended_at is None)
    deadline = current.started_at + max(0, session.target_seconds * 1000 - closed_ms)
    if at >= deadline:
        current.ended_at = deadline
        session.status, session.ended_at = "completed", deadline
        db.flush()


def settle_active(db, at):
    active = db.scalar(
        select(FocusSession).where(FocusSession.user_id == 1, FocusSession.status == "running")
    )
    if active:
        settle(db, active, at)


def session_view(db, session, at):
    settle(db, session, at)
    pieces = intervals(db, session.id)
    elapsed = sum(
        max(0, (p.ended_at if p.ended_at is not None else at) - p.started_at) for p in pieces
    )
    result = record_view(session)
    result.update(
        elapsed_ms=elapsed,
        remaining_ms=max(0, session.target_seconds * 1000 - elapsed),
        server_time=at,
        intervals=[record_view(p) for p in pieces],
    )
    return result


def start(db, data, at):
    settle_active(db, at)
    if db.scalar(
        select(FocusSession.id).where(
            FocusSession.user_id == 1, FocusSession.status.in_(["running", "paused"])
        )
    ):
        conflict("FOCUS_SESSION_CONFLICT", "已有进行中的专注，请先结束当前会话。")
    task = executable(db, data.task_id)
    if data.plan_id is not None:
        plan = owned(db, DailyPlan, data.plan_id)
        if (
            plan.task_id != task.id
            or plan.status != "planned"
            or plan.plan_date > local_day(at, user(db).timezone).isoformat()
        ):
            conflict("INVALID_SESSION_PLAN", "专注需要关联该任务当前或过去日期的未完成计划。")
    session = FocusSession(
        **data.model_dump(exclude={"target_seconds"}),
        target_seconds=data.target_seconds or user(db).focus_seconds,
        started_at=at,
    )
    db.add(session)
    db.flush()
    db.add(FocusInterval(session_id=session.id, started_at=at))
    task.status, task.updated_at = "in_progress", at
    db.flush()
    return session_view(db, session, at)


def transition(db, session_id, action, at):
    session = owned(db, FocusSession, session_id)
    settle(db, session, at)
    if action == "complete":
        if session.status != "completed":
            conflict("FOCUS_NOT_FINISHED", "目标时长尚未达到，可选择中断并保留已投入时间。")
    elif action == "pause":
        if session.status == "running":
            current = next(p for p in intervals(db, session.id) if p.ended_at is None)
            current.ended_at, session.status = max(at, current.started_at), "paused"
        elif session.status != "paused":
            conflict("FOCUS_SESSION_CLOSED", "专注已经结束。")
    elif action == "resume":
        if session.status == "paused":
            db.add(FocusInterval(session_id=session.id, started_at=at))
            session.status = "running"
        elif session.status != "running":
            conflict("FOCUS_SESSION_CLOSED", "专注已经结束。")
    elif action == "interrupt":
        if session.status in {"running", "paused"}:
            for piece in intervals(db, session.id):
                if piece.ended_at is None:
                    piece.ended_at = max(at, piece.started_at)
            session.status, session.ended_at = "interrupted", at
        elif session.status != "interrupted":
            conflict("FOCUS_SESSION_CLOSED", "专注已经完成。")
    db.flush()
    return session_view(db, session, at)
