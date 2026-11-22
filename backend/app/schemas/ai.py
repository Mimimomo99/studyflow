from datetime import date as Date
from typing import Annotated, Literal

from pydantic import ConfigDict, Field, model_validator

from app.schemas import Input, PositiveId

Text = Annotated[str, Field(min_length=1, max_length=2000)]
Metric = Literal[
    "planned_count",
    "completed_on_time_count",
    "completion_rate",
    "focus_ms",
    "review_count",
    "review_accuracy",
    "legacy_focus_ms",
    "completion_time_unknown_count",
]


class MemoryRequest(Input):
    card_ids: list[PositiveId] = Field(default_factory=list, max_length=8)
    limit: int = Field(default=5, ge=1, le=8)
    ever_failed: bool = False

    @model_validator(mode="after")
    def unique_cards(self):
        if len(self.card_ids) != len(set(self.card_ids)):
            raise ValueError("单词卡片编号不能重复。")
        return self


class LearningReviewRequest(Input):
    period: Literal["daily", "weekly"] = "daily"
    date: Date | None = None
    week_start: Date | None = None

    @model_validator(mode="after")
    def period_dates(self):
        if self.period == "daily" and self.week_start is not None:
            raise ValueError("每日复盘请填写 date，每周复盘才使用 week_start。")
        if self.period == "weekly" and self.date is not None:
            raise ValueError("每周复盘请填写 week_start。")
        return self


class AIOutput(Input):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)


class MemoryEntry(AIOutput):
    card_id: PositiveId
    word: Annotated[str, Field(min_length=1, max_length=200)]
    sentence: Text
    translation: Text
    memory_tip: Text


class MicroStory(AIOutput):
    english: Annotated[str, Field(min_length=1, max_length=4000)]
    chinese: Annotated[str, Field(min_length=1, max_length=4000)]


class MemoryOutput(AIOutput):
    title: Annotated[str, Field(min_length=1, max_length=200)]
    entries: list[MemoryEntry] = Field(min_length=1, max_length=8)
    story: MicroStory


class Observation(AIOutput):
    metric: Metric
    value: float | None
    explanation: Text


class Suggestion(AIOutput):
    action: Text
    basis_metrics: list[Metric] = Field(min_length=1, max_length=4)
    expected_benefit: Text


class LearningReviewOutput(AIOutput):
    summary: Text
    observations: list[Observation] = Field(min_length=1, max_length=5)
    hypotheses: list[Text] = Field(max_length=3)
    suggestions: list[Suggestion] = Field(min_length=1, max_length=3)


class ConnectionOutput(AIOutput):
    message: Annotated[str, Field(min_length=1, max_length=100)]
