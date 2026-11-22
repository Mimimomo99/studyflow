from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(default="本地用户")
    timezone: Mapped[str] = mapped_column(default="Asia/Shanghai")
    focus_seconds: Mapped[int] = mapped_column(default=1500)
    rest_seconds: Mapped[int] = mapped_column(default=300)
    theme: Mapped[str] = mapped_column(default="light")
    auto_cycle: Mapped[bool] = mapped_column(Boolean, default=False)
    legacy_settings: Mapped[dict] = mapped_column(JSON, default=dict)


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("kind IN ('goal','phase','task')"),
        CheckConstraint("status IN ('todo','in_progress','done')"),
        CheckConstraint("estimated_seconds >= 0"),
        UniqueConstraint("user_id", "source_key"),
        Index("ix_tasks_parent", "user_id", "parent_id", "sort_order"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), default=1)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id"))
    kind: Mapped[str] = mapped_column(String(16), default="task")
    title: Mapped[str]
    description: Mapped[str] = mapped_column(default="")
    notes: Mapped[str] = mapped_column(default="")
    priority: Mapped[str] = mapped_column(default="none")
    sort_order: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(default="todo")
    estimated_seconds: Mapped[int] = mapped_column(default=0)
    completed_at: Mapped[int | None]
    archived_at: Mapped[int | None]
    created_at: Mapped[int]
    updated_at: Mapped[int]
    source_key: Mapped[str | None]
    legacy_metadata: Mapped[dict] = mapped_column(JSON, default=dict)


class DailyPlan(Base):
    __tablename__ = "daily_plans"
    __table_args__ = (
        UniqueConstraint("user_id", "task_id", "plan_date"),
        CheckConstraint("status IN ('planned','completed','cancelled')"),
        Index("ix_plans_day", "user_id", "plan_date"),
        Index(
            "uq_plans_active_task",
            "user_id",
            "task_id",
            unique=True,
            sqlite_where=text("status = 'planned'"),
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), default=1)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"))
    plan_date: Mapped[str] = mapped_column(String(10))
    title_snapshot: Mapped[str]
    estimated_seconds_snapshot: Mapped[int]
    status: Mapped[str] = mapped_column(default="planned")
    completed_at: Mapped[int | None]
    completion_time_known: Mapped[bool] = mapped_column(Boolean, default=True)
    cancelled_at: Mapped[int | None]
    created_at: Mapped[int]


class FocusSession(Base):
    __tablename__ = "focus_sessions"
    __table_args__ = (
        CheckConstraint("status IN ('running','paused','completed','interrupted')"),
        CheckConstraint("target_seconds BETWEEN 60 AND 10800"),
        Index(
            "uq_focus_active_user",
            "user_id",
            unique=True,
            sqlite_where=text("status IN ('running','paused')"),
        ),
        Index("ix_focus_task", "user_id", "task_id", "started_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), default=1)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id"))
    plan_id: Mapped[int | None] = mapped_column(ForeignKey("daily_plans.id"))
    target_seconds: Mapped[int]
    status: Mapped[str] = mapped_column(default="running")
    started_at: Mapped[int]
    ended_at: Mapped[int | None]


class FocusInterval(Base):
    __tablename__ = "focus_intervals"
    __table_args__ = (
        CheckConstraint("ended_at IS NULL OR ended_at >= started_at"),
        Index("uq_interval_open", "session_id", unique=True, sqlite_where=text("ended_at IS NULL")),
        Index("ix_interval_time", "started_at", "ended_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("focus_sessions.id"))
    started_at: Mapped[int]
    ended_at: Mapped[int | None]


class VocabularyCard(Base):
    __tablename__ = "vocabulary_cards"
    __table_args__ = (
        UniqueConstraint("user_id", "word_key"),
        CheckConstraint("ease_factor >= 1.3 AND interval_days >= 0 AND repetitions >= 0"),
        Index("ix_cards_due", "user_id", "due_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), default=1)
    word: Mapped[str]
    word_key: Mapped[str]
    meaning: Mapped[str]
    example: Mapped[str] = mapped_column(default="")
    ease_factor: Mapped[float] = mapped_column(default=2.5)
    interval_days: Mapped[int] = mapped_column(default=0)
    repetitions: Mapped[int] = mapped_column(default=0)
    due_at: Mapped[int]
    last_reviewed_at: Mapped[int | None]
    last_scheduled_date: Mapped[str | None]
    version: Mapped[int] = mapped_column(default=1)
    created_at: Mapped[int]


class ReviewLog(Base):
    __tablename__ = "review_logs"
    __table_args__ = (
        CheckConstraint("grade BETWEEN 0 AND 5"),
        CheckConstraint("elapsed_ms >= 0"),
        Index("ix_review_card_time", "card_id", "reviewed_at", "id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    card_id: Mapped[int] = mapped_column(ForeignKey("vocabulary_cards.id"))
    focus_session_id: Mapped[int | None] = mapped_column(ForeignKey("focus_sessions.id"))
    grade: Mapped[int]
    answer_text: Mapped[str | None]
    elapsed_ms: Mapped[int] = mapped_column(default=0)
    reviewed_at: Mapped[int]
    is_practice: Mapped[bool] = mapped_column(Boolean)
    before_state: Mapped[dict] = mapped_column(JSON)
    after_state: Mapped[dict] = mapped_column(JSON)
    scheduler_version: Mapped[str]


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), default=1)
    kind: Mapped[str]
    status: Mapped[str]
    input_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    output: Mapped[dict | None] = mapped_column(JSON)
    model: Mapped[str | None]
    prompt_version: Mapped[str | None]
    error_code: Mapped[str | None]
    started_at: Mapped[int]
    finished_at: Mapped[int | None]


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    __table_args__ = (UniqueConstraint("user_id", "scope", "request_key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), default=1)
    scope: Mapped[str]
    request_key: Mapped[str]
    request_hash: Mapped[str]
    response: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[int]


class LegacyDailyStat(Base):
    __tablename__ = "legacy_daily_stats"
    __table_args__ = (
        UniqueConstraint("user_id", "source", "day"),
        CheckConstraint("count >= 0 AND duration_ms >= 0"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), default=1)
    source: Mapped[str] = mapped_column(default="pomodoro")
    day: Mapped[str] = mapped_column(String(10))
    count: Mapped[int] = mapped_column(Integer)
    duration_ms: Mapped[int] = mapped_column(Integer)
    imported_at: Mapped[int]
