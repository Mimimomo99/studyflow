from datetime import date

from sqlalchemy import select

from app.core.errors import conflict
from app.models import DailyPlan, FocusSession, Task
from app.services.common import day_bounds, local_day, owned, record_view, user


def validate_parent(db, kind, parent_id, task_id=None):
    if kind == "goal" and parent_id is not None:
        conflict("INVALID_PARENT", "目标必须位于根层级。")
    if kind == "phase" and parent_id is None:
        conflict("INVALID_PARENT", "阶段需要关联目标。")
    if parent_id is None:
        return
    parent = owned(db, Task, parent_id)
    if parent.id == task_id or (kind, parent.kind) not in {("phase", "goal"), ("task", "phase")}:
        conflict("INVALID_PARENT", "支持目标 → 阶段 → 任务，或独立任务。")
    ensure_unarchived(db, parent)


def ensure_unarchived(db, task):
    current = task
    while current is not None:
        if current.archived_at is not None:
            conflict("TASK_ARCHIVED", "任务或其所属目标已归档。")
        current = owned(db, Task, current.parent_id) if current.parent_id else None


def executable(db, task_id):
    task = owned(db, Task, task_id)
    ensure_unarchived(db, task)
    if task.kind != "task":
        conflict("NOT_EXECUTABLE", "请为具体任务安排计划或启动专注。")
    if task.status == "done":
        conflict("TASK_ALREADY_DONE", "任务已完成，请先恢复为未完成。")
    return task


def task_view(db, task):
    result = record_view(task)
    if task.kind == "task":
        plan = db.scalar(
            select(DailyPlan)
            .where(DailyPlan.task_id == task.id, DailyPlan.status != "cancelled")
            .order_by(DailyPlan.id.desc())
            .limit(1)
        )
        result["scheduled_plan"] = record_view(plan) if plan else None
        return result
    children = list(
        db.scalars(select(Task).where(Task.parent_id == task.id).order_by(Task.sort_order, Task.id))
    )
    if task.kind == "goal":
        groups = [
            list(db.scalars(select(Task).where(Task.parent_id == phase.id))) for phase in children
        ]
    else:
        groups = [children]
    groups = [group for group in groups if group]
    leaves = [leaf for group in groups for leaf in group]
    done = sum(leaf.status == "done" for leaf in leaves)
    result.update(
        total_tasks=len(leaves),
        completed_tasks=done,
        task_progress=done / len(leaves) if leaves else None,
        progress=sum(sum(t.status == "done" for t in g) / len(g) for g in groups) / len(groups)
        if groups
        else None,
        status=(
            "done"
            if leaves and done == len(leaves)
            else "in_progress"
            if any(t.status in {"done", "in_progress"} for t in leaves)
            else "todo"
        ),
    )
    return result


def create_task(db, data, at):
    validate_parent(db, data.kind, data.parent_id)
    task = Task(**data.model_dump(exclude={"plan_date"}), created_at=at, updated_at=at)
    db.add(task)
    db.flush()
    if data.plan_date is not None:
        from app.schemas import PlanCreate

        create_plan(db, PlanCreate(task_id=task.id, plan_date=data.plan_date), at)
    return task_view(db, task)


def patch_task(db, task_id, data, at):
    task = owned(db, Task, task_id)
    values = data.model_dump(exclude_unset=True)
    plan_date = values.pop("plan_date", None)
    if "parent_id" in values:
        validate_parent(db, task.kind, values["parent_id"], task.id)
    if "status" in values:
        if task.kind != "task":
            conflict("DERIVED_STATUS", "目标和阶段的完成状态根据下级任务计算。")
        if values["status"] != task.status:
            plans = list(
                db.scalars(
                    select(DailyPlan).where(
                        DailyPlan.task_id == task.id, DailyPlan.status != "cancelled"
                    )
                )
            )
            if task.status == "done" and any(
                p.plan_date < local_day(at, user(db).timezone).isoformat() for p in plans
            ):
                conflict("HISTORY_LOCKED", "历史完成记录已保留，请为新一轮工作创建任务。")
            if values["status"] == "done":
                if db.scalar(
                    select(FocusSession.id).where(
                        FocusSession.task_id == task.id,
                        FocusSession.status.in_(["running", "paused"]),
                    )
                ):
                    conflict("FOCUS_ACTIVE", "请先完成或中断当前专注。")
                task.completed_at = at
                for plan in plans:
                    if plan.status == "planned":
                        plan.status, plan.completed_at = "completed", at
                        plan.completion_time_known = True
            else:
                task.completed_at = None
                for plan in plans:
                    plan.status, plan.completed_at = "planned", None
    archived = values.pop("archived", None)
    if archived is not None:
        descendants = {task.id}
        all_tasks = list(db.scalars(select(Task)))
        for _ in range(2):
            descendants.update(t.id for t in all_tasks if t.parent_id in descendants)
        if archived and db.scalar(
            select(FocusSession.id).where(
                FocusSession.task_id.in_(descendants),
                FocusSession.status.in_(["running", "paused"]),
            )
        ):
            conflict("FOCUS_ACTIVE", "请先结束目标下正在进行的专注。")
        task.archived_at = at if archived else None
    for key, value in values.items():
        setattr(task, key, value)
    task.updated_at = at
    db.flush()
    if "plan_date" in data.model_fields_set:
        if task.kind != "task":
            conflict("NOT_EXECUTABLE", "只有具体任务可以安排执行日期。")
        plan = db.scalar(
            select(DailyPlan)
            .where(DailyPlan.task_id == task.id, DailyPlan.status != "cancelled")
            .order_by(DailyPlan.id.desc())
            .limit(1)
        )
        if plan_date is not None and plan and plan.plan_date == plan_date.isoformat():
            pass
        elif plan and plan.status == "planned":
            change_plan(db, plan.id, at, plan_date)
        elif plan_date is not None:
            from app.schemas import PlanCreate

            create_plan(db, PlanCreate(task_id=task.id, plan_date=plan_date), at)
    return task_view(db, task)


def create_plan(db, data, at, allow_history=False):
    task = executable(db, data.task_id)
    if not allow_history and data.plan_date < local_day(at, user(db).timezone):
        conflict("HISTORY_LOCKED", "过去日期的计划已锁定。")
    plan = DailyPlan(
        task_id=task.id,
        plan_date=data.plan_date.isoformat(),
        title_snapshot=task.title,
        estimated_seconds_snapshot=task.estimated_seconds,
        created_at=at,
    )
    db.add(plan)
    db.flush()
    return record_view(plan)


def change_plan(db, plan_id, at, new_date=None):
    plan = owned(db, DailyPlan, plan_id)
    if plan.status != "planned":
        conflict("PLAN_CLOSED", "该计划已完成或取消。")
    today = local_day(at, user(db).timezone).isoformat()
    if plan.plan_date < today and new_date is None:
        conflict("HISTORY_LOCKED", "历史计划保留在原日期，可将待办任务重新安排。")
    if new_date is not None and (
        new_date.isoformat() == plan.plan_date or new_date.isoformat() < today
    ):
        conflict("INVALID_PLAN_DATE", "请选择另一个当前或未来日期。")
    plan.status, plan.cancelled_at = "cancelled", at
    db.flush()
    if new_date is None:
        return record_view(plan)
    from app.schemas import PlanCreate

    result = create_plan(db, PlanCreate(task_id=plan.task_id, plan_date=new_date), at)
    return {"previous": record_view(plan), "plan": result}


def plan_view(db, plan, at):
    result = record_view(plan)
    _, cutoff = day_bounds(date.fromisoformat(plan.plan_date), user(db).timezone)
    result["completed_on_time"] = (
        plan.completed_at < cutoff if plan.completed_at is not None else None
    )
    result["overdue"] = plan.status == "planned" and at >= cutoff
    return result
