from sqlalchemy import select

from app.models import DailyPlan, LegacyDailyStat, Task
from app.services.common import user


def shiguang(db, backup, at):
    created, skipped = 0, 0

    def add(kind, old, parent_id=None, order=0, archived=False):
        nonlocal created, skipped
        key = f"shiguang:{kind}:{old.id}"
        existing = db.scalar(select(Task).where(Task.user_id == 1, Task.source_key == key))
        if existing:
            skipped += 1
            return existing, False
        priority = {"无": "none", "低": "low", "中": "medium", "高": "high"}
        metadata = old.model_dump(mode="json", exclude={"phases", "tasks"})
        task = Task(
            kind=kind,
            title=old.name,
            parent_id=parent_id,
            description=getattr(old, "description", ""),
            notes=old.notes,
            priority=priority.get(getattr(old, "priority", "无"), "none"),
            sort_order=order,
            status="done" if getattr(old, "done", False) else "todo",
            # Legacy done flags contain no timestamp. Do not fabricate one.
            completed_at=None,
            archived_at=at if archived else None,
            created_at=at,
            updated_at=at,
            source_key=key,
            legacy_metadata=metadata,
        )
        db.add(task)
        db.flush()
        created += 1
        return task, True

    for gi, goal in enumerate(backup.goals):
        root, _ = add("goal", goal, order=gi, archived=goal.archived)
        for pi, phase in enumerate(goal.phases):
            group, _ = add("phase", phase, root.id, pi)
            for ti, old_task in enumerate(phase.tasks):
                task, is_new = add("task", old_task, group.id, ti)
                if is_new and old_task.date:
                    db.add(
                        DailyPlan(
                            task_id=task.id,
                            plan_date=old_task.date.isoformat(),
                            title_snapshot=task.title,
                            estimated_seconds_snapshot=0,
                            status="completed" if old_task.done else "planned",
                            completion_time_known=not old_task.done,
                            created_at=at,
                        )
                    )
    db.flush()
    return {
        "created_nodes": created,
        "skipped_existing_nodes": skipped,
        "warnings": ["旧已完成任务缺少完成时间，历史完成率将标记为未知。"],
        "mode": "merge_without_overwriting_existing_nodes",
    }


def pomodoro(db, backup, at):
    profile = user(db)
    settings = backup.settings
    profile.focus_seconds, profile.rest_seconds = (
        settings.focusMinutes * 60,
        settings.restMinutes * 60,
    )
    profile.theme, profile.auto_cycle = settings.theme, settings.autoCycle
    profile.legacy_settings = settings.model_dump(mode="json")
    for day, entry in backup.stats.items():
        row = db.scalar(
            select(LegacyDailyStat).where(
                LegacyDailyStat.user_id == 1,
                LegacyDailyStat.source == "pomodoro",
                LegacyDailyStat.day == day.isoformat(),
            )
        )
        if row is None:
            row = LegacyDailyStat(day=day.isoformat())
            db.add(row)
        # Absolute daily totals replace the same source/day; they are never added twice.
        row.count, row.duration_ms, row.imported_at = entry.count, entry.durationMs, at
    db.flush()
    return {
        "imported_days": len(backup.stats),
        "focus_seconds": profile.focus_seconds,
        "rest_seconds": profile.rest_seconds,
        "warnings": [
            "旧统计按原完成日期归属，缺少会话明细、跨日区间和任务关联。",
            "桌面快捷键、托盘、悬浮窗与壁纸设置已作为原始信息保留。",
        ],
    }
