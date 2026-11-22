from datetime import timedelta

from sqlalchemy import select

from app.models import (
    DailyPlan,
    FocusInterval,
    FocusSession,
    LegacyDailyStat,
    ReviewLog,
    VocabularyCard,
)
from app.services.common import day_bounds, user


def daily(db, day, at):
    timezone = user(db).timezone
    start, end = day_bounds(day, timezone)
    cutoff = min(end, at)
    plans = list(
        db.scalars(
            select(DailyPlan).where(DailyPlan.user_id == 1, DailyPlan.plan_date == day.isoformat())
        )
    )
    known_done = sum(
        p.completed_at is not None and p.completed_at < end and p.completed_at <= at for p in plans
    )
    unknown = sum(p.status == "completed" and not p.completion_time_known for p in plans)
    cancelled = sum(p.cancelled_at is not None and p.cancelled_at <= cutoff for p in plans)
    # Running sessions also contribute their observed, capped elapsed time.
    pieces = db.execute(
        select(FocusInterval, FocusSession.task_id)
        .join(FocusSession, FocusInterval.session_id == FocusSession.id)
        .where(FocusSession.user_id == 1, FocusInterval.started_at < cutoff)
    ).all()
    duration_ms, task_ms = 0, {}
    for piece, task_id in pieces:
        piece_end = min(cutoff, piece.ended_at if piece.ended_at is not None else at)
        overlap = max(0, piece_end - max(start, piece.started_at))
        duration_ms += overlap
        if overlap:
            task_ms[task_id] = task_ms.get(task_id, 0) + overlap
    completed_focus = list(
        db.scalars(
            select(FocusSession).where(
                FocusSession.user_id == 1,
                FocusSession.status == "completed",
                FocusSession.ended_at >= start,
                FocusSession.ended_at < end,
                FocusSession.ended_at <= at,
            )
        )
    )
    logs = list(
        db.scalars(
            select(ReviewLog)
            .join(VocabularyCard)
            .where(
                VocabularyCard.user_id == 1,
                ReviewLog.reviewed_at >= start,
                ReviewLog.reviewed_at < end,
                ReviewLog.reviewed_at <= at,
            )
        )
    )
    correct = sum(log.grade >= 3 for log in logs)
    legacy = db.scalar(
        select(LegacyDailyStat).where(
            LegacyDailyStat.user_id == 1,
            LegacyDailyStat.source == "pomodoro",
            LegacyDailyStat.day == day.isoformat(),
        )
    )
    legacy_ms = legacy.duration_ms if legacy else 0
    legacy_count = legacy.count if legacy else 0
    return {
        "date": day.isoformat(),
        "timezone": timezone,
        "as_of": at,
        "planned_count": len(plans),
        "completed_on_time_count": known_done,
        "completion_time_unknown_count": unknown,
        "cancelled_count": cancelled,
        "completion_rate": known_done / len(plans) if plans and not unknown else None,
        "tracked_focus_ms": duration_ms,
        "legacy_focus_ms": legacy_ms,
        "focus_ms": duration_ms + legacy_ms,
        "completed_pomodoros": len(completed_focus),
        "legacy_pomodoros": legacy_count,
        "total_pomodoros": len(completed_focus) + legacy_count,
        "review_count": len(logs),
        "correct_review_count": correct,
        "review_accuracy": correct / len(logs) if logs else None,
        "practice_review_count": sum(log.is_practice for log in logs),
        "focus_by_task": [
            {"task_id": task_id, "focus_ms": ms} for task_id, ms in sorted(task_ms.items())
        ],
        "legacy_attribution": "completion_day_only" if legacy else None,
    }


def weekly(db, start, at):
    days = [daily(db, start + timedelta(days=i), at) for i in range(7)]
    fields = (
        "planned_count",
        "completed_on_time_count",
        "completion_time_unknown_count",
        "cancelled_count",
        "focus_ms",
        "tracked_focus_ms",
        "legacy_focus_ms",
        "completed_pomodoros",
        "legacy_pomodoros",
        "total_pomodoros",
        "review_count",
        "correct_review_count",
        "practice_review_count",
    )
    totals = {name: sum(day[name] for day in days) for name in fields}
    totals["completion_rate"] = (
        totals["completed_on_time_count"] / totals["planned_count"]
        if totals["planned_count"] and not totals["completion_time_unknown_count"]
        else None
    )
    totals["review_accuracy"] = (
        totals["correct_review_count"] / totals["review_count"] if totals["review_count"] else None
    )
    return {
        "week_start": start.isoformat(),
        "timezone": user(db).timezone,
        "as_of": at,
        "days": days,
        "totals": totals,
    }
