from datetime import date as Date
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator

Title = Annotated[str, Field(min_length=1, max_length=300)]
PositiveId = Annotated[int, Field(gt=0)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class TaskCreate(Input):
    title: Title
    kind: Literal["goal", "phase", "task"] = "task"
    parent_id: PositiveId | None = None
    description: str = Field(default="", max_length=10000)
    notes: str = Field(default="", max_length=10000)
    priority: Literal["none", "low", "medium", "high"] = "none"
    sort_order: int = Field(default=0, ge=0)
    estimated_seconds: int = Field(default=0, ge=0, le=31536000)
    plan_date: Date | None = None


class TaskPatch(Input):
    title: Title | None = None
    parent_id: PositiveId | None = None
    description: str | None = Field(default=None, max_length=10000)
    notes: str | None = Field(default=None, max_length=10000)
    priority: Literal["none", "low", "medium", "high"] | None = None
    sort_order: int | None = Field(default=None, ge=0)
    estimated_seconds: int | None = Field(default=None, ge=0, le=31536000)
    status: Literal["todo", "in_progress", "done"] | None = None
    archived: bool | None = None
    plan_date: Date | None = None

    @model_validator(mode="after")
    def reject_null(self):
        for name in self.model_fields_set - {"parent_id", "plan_date"}:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class PlanCreate(Input):
    task_id: PositiveId
    plan_date: Date


class Reschedule(Input):
    plan_date: Date


class FocusCreate(Input):
    task_id: PositiveId
    plan_id: PositiveId | None = None
    target_seconds: int | None = Field(default=None, ge=60, le=10800)


class CardCreate(Input):
    word: Annotated[str, Field(min_length=1, max_length=200)]
    meaning: Annotated[str, Field(min_length=1, max_length=4000)]
    example: str = Field(default="", max_length=8000)


class CardPatch(Input):
    meaning: Annotated[str, Field(min_length=1, max_length=4000)] | None = None
    example: str | None = Field(default=None, max_length=8000)

    @model_validator(mode="after")
    def reject_null(self):
        if any(getattr(self, key) is None for key in self.model_fields_set):
            raise ValueError("Card content cannot be null")
        return self


class ReviewCreate(Input):
    card_id: PositiveId
    version: int = Field(ge=1)
    grade: int = Field(ge=0, le=5)
    answer_text: str | None = Field(default=None, max_length=8000)
    elapsed_ms: int = Field(default=0, ge=0, le=86400000)
    focus_session_id: PositiveId | None = None


class SettingsPatch(Input):
    display_name: Title | None = None
    timezone: str | None = None
    focus_seconds: int | None = Field(default=None, ge=60, le=10800)
    rest_seconds: int | None = Field(default=None, ge=60, le=10800)
    theme: Literal["dark", "light"] | None = None
    auto_cycle: bool | None = None

    @field_validator("timezone")
    @classmethod
    def timezone_exists(cls, value):
        if value is not None:
            try:
                ZoneInfo(value)
            except (ZoneInfoNotFoundError, ValueError) as exc:
                raise ValueError("Unknown IANA timezone") from exc
        return value

    @model_validator(mode="after")
    def reject_null(self):
        if any(getattr(self, key) is None for key in self.model_fields_set):
            raise ValueError("Settings cannot be null")
        return self


class LegacyInput(BaseModel):
    # Unknown legacy fields are preserved as migration provenance, never executed.
    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)


class LegacyTask(LegacyInput):
    id: Annotated[str, Field(min_length=1, max_length=128)]
    name: Title
    done: StrictBool = False
    date: Date | None = None
    priority: Literal["无", "低", "中", "高"] = "无"
    notes: str = Field(default="", max_length=10000)

    @field_validator("date", mode="before")
    @classmethod
    def empty_date(cls, value):
        return None if value == "" else value


class LegacyPhase(LegacyInput):
    id: Annotated[str, Field(min_length=1, max_length=128)]
    name: Title
    notes: str = Field(default="", max_length=10000)
    tasks: list[LegacyTask] = Field(default_factory=list, max_length=10000)


class LegacyGoal(LegacyInput):
    id: Annotated[str, Field(min_length=1, max_length=128)]
    name: Title
    description: str = Field(default="", max_length=10000)
    notes: str = Field(default="", max_length=10000)
    archived: StrictBool = False
    phases: list[LegacyPhase] = Field(default_factory=list, max_length=1000)


class ShiguangBackup(Input):
    version: Literal[1]
    goals: list[LegacyGoal] = Field(max_length=1000)

    @model_validator(mode="after")
    def validate_identifiers(self):
        keys = set()
        for goal in self.goals:
            nodes = [("goal", goal.id)]
            for phase in goal.phases:
                nodes.append(("phase", phase.id))
                nodes.extend(("task", task.id) for task in phase.tasks)
            for key in nodes:
                if key in keys:
                    raise ValueError("Duplicate legacy identifier")
                keys.add(key)
        if len(keys) > 20000:
            raise ValueError("At most 20000 nodes may be imported at once")
        return self


class PomodoroSettings(LegacyInput):
    focusMinutes: int = Field(default=25, ge=1, le=180, strict=True)
    restMinutes: int = Field(default=5, ge=1, le=180, strict=True)
    autoCycle: StrictBool = False
    theme: Literal["dark", "light"] = "dark"


class PomodoroStat(Input):
    count: int = Field(ge=0, le=9007199254740991, strict=True)
    durationMs: int = Field(ge=0, le=9007199254740991, strict=True)


class PomodoroBackup(Input):
    settings: PomodoroSettings
    stats: dict[Date, PomodoroStat] = Field(default_factory=dict, max_length=20000)
