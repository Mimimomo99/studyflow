import asyncio
import hashlib
import json
import logging
import math
import re
import unicodedata
from datetime import timedelta
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import LLMSettings
from app.core.errors import DomainError, conflict
from app.integrations.llm import ERRORS, LLMClient, LLMFailure
from app.models import AgentRun, IdempotencyRecord
from app.schemas.ai import ConnectionOutput, LearningReviewOutput, MemoryOutput
from app.services import focus, memory, reports
from app.services.common import day_bounds, local_day, owned, record_view, user

logger = logging.getLogger("studyflow.agents")
PROMPTS = Path(__file__).resolve().parent / "prompts"
METRICS = (
    "planned_count",
    "completed_on_time_count",
    "completion_rate",
    "focus_ms",
    "review_count",
    "review_accuracy",
    "legacy_focus_ms",
    "completion_time_unknown_count",
)
OUTPUT_MODELS = {
    "memory_context": MemoryOutput,
    "learning_review": LearningReviewOutput,
    "connection_test": ConnectionOutput,
}
PROMPT_VERSIONS = {
    "memory_context": "memory-context-v1",
    "learning_review": "learning-review-v1",
    "connection_test": "connection-test-v1",
}


def chinese(value):
    return any("\u4e00" <= char <= "\u9fff" for char in value)


def word_present(word, text):
    word = unicodedata.normalize("NFKC", word).casefold()
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text) is not None


def validate_content(kind, content, snapshot):
    valid = True
    if kind == "memory_context":
        cards = {card["card_id"]: card for card in snapshot["cards"]}
        entries = content["entries"]
        valid = (
            len(entries) == len(cards)
            and {item["card_id"] for item in entries} == set(cards)
            and chinese(content["title"])
            and chinese(content["story"]["chinese"])
        )
        for item in entries:
            source = cards.get(item["card_id"])
            valid = valid and bool(source) and item["word"] == source["word"]
            valid = valid and word_present(item["word"], item["sentence"])
            valid = valid and word_present(item["word"], content["story"]["english"])
            valid = valid and chinese(item["translation"]) and chinese(item["memory_tip"])
    elif kind == "learning_review":
        facts = snapshot["facts"]
        valid = chinese(content["summary"])
        for observation in content["observations"]:
            actual, expected = observation["value"], facts[observation["metric"]]
            valid = valid and (
                actual is None
                if expected is None
                else actual is not None and math.isclose(actual, expected, rel_tol=1e-9)
            )
            valid = valid and chinese(observation["explanation"])
        valid = valid and all("可能" in value for value in content["hypotheses"])
        valid = valid and all(
            chinese(value["action"]) and chinese(value["expected_benefit"])
            for value in content["suggestions"]
        )
    else:
        valid = chinese(content["message"])
    if not valid:
        raise LLMFailure("LLM_INVALID_OUTPUT")


def run_view(run):
    result = record_view(run)
    stored = run.output or {}
    result["output"] = stored.get("content")
    result["usage"] = stored.get("usage", {})
    result["provider_request_id"] = stored.get("request_id")
    result["attempts"] = stored.get("attempts", 0)
    result["error_message"] = ERRORS.get(run.error_code, (None, None))[1]
    return result


class AgentService:
    def __init__(self, engine, clock, settings_provider=None, client_factory=None):
        self.engine, self.clock = engine, clock
        self.settings_provider = settings_provider or LLMSettings
        self.client_factory = client_factory or LLMClient

    def configuration(self):
        try:
            return self.settings_provider()
        except (ValueError, ValidationError):
            status, message = ERRORS["LLM_CONFIG_INVALID"]
            raise DomainError(status, "LLM_CONFIG_INVALID", message) from None

    def status(self):
        try:
            config = self.configuration()
        except DomainError as exc:
            return {"configured": False, "message": exc.message, "error_code": exc.code}
        return {
            "configured": config.configured,
            "base_url": config.base_url,
            "model": config.model,
            "response_format": config.response_format,
            "max_retries": config.max_retries,
            "message": "配置已填写，可进行连接测试。"
            if config.configured
            else "请在项目根目录的 .env 填写 LLM_API_KEY，然后测试连接。",
        }

    def expire_stale(self, db, at):
        # No queued jobs are silently resumed or charged again after a restart.
        stale = db.scalars(
            select(AgentRun).where(
                AgentRun.user_id == 1,
                AgentRun.status == "running",
                AgentRun.started_at < at - 150000,
            )
        )
        for run in stale:
            run.status, run.error_code, run.finished_at = "failed", "AGENT_INTERRUPTED", at
        db.flush()

    def snapshot(self, db, kind, request, at):
        if kind == "connection_test":
            return {"purpose": "连接测试，不包含个人学习数据。"}
        if kind == "memory_context":
            candidates = memory.mistakes(db, request.ever_failed)
            if request.card_ids:
                available = {row["card"]["id"]: row for row in candidates}
                if any(card_id not in available for card_id in request.card_ids):
                    raise DomainError(
                        422, "NO_MATCHING_MISTAKES", "所选卡片没有符合条件的错题记录。"
                    )
                selected = [available[card_id] for card_id in request.card_ids]
            else:
                selected = candidates[: request.limit]
            if not selected:
                raise DomainError(
                    422, "NO_MISTAKES", "还没有错题记录，请先添加单词并完成一次复习。"
                )
            return {
                "as_of": at,
                "cards": [
                    {
                        "card_id": row["card"]["id"],
                        "word": row["card"]["word"],
                        "meaning": row["card"]["meaning"][:600],
                        "source_review_id": row["review"]["id"],
                        "grade": row["review"]["grade"],
                        "answer_text": (row["review"]["answer_text"] or "")[:300],
                    }
                    for row in selected
                ],
            }
        timezone = user(db).timezone
        today = local_day(at, timezone)
        if request.period == "daily":
            start = request.date or today
            if start > today:
                raise DomainError(422, "FUTURE_REVIEW", "请选择今天或过去的复盘周期。")
            report = reports.daily(db, start, at)
            report.pop("focus_by_task", None)
            facts = {name: report[name] for name in METRICS}
            end = start
        else:
            start = request.week_start or today - timedelta(days=today.weekday())
            if start > today:
                raise DomainError(422, "FUTURE_REVIEW", "请选择今天或过去的复盘周期。")
            report = reports.weekly(db, start, at)
            for day in report["days"]:
                day.pop("focus_by_task", None)
            facts = {name: report["totals"][name] for name in METRICS}
            end = start + timedelta(days=6)
        if not (facts["planned_count"] or facts["focus_ms"] or facts["review_count"]):
            raise DomainError(422, "NO_LEARNING_DATA", "该周期还没有计划、专注或复习记录。")
        return {
            "period": request.period,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "timezone": timezone,
            "as_of": at,
            "facts": facts,
            "report": report,
            "period_status": "ongoing" if at < day_bounds(end, timezone)[1] else "closed",
        }

    def prepare(self, kind, request, key, config):
        at = self.clock()
        payload = request.model_dump(mode="json") if request is not None else {}
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        scope = "agent:" + kind
        with Session(self.engine, expire_on_commit=False) as db, db.begin():
            self.expire_stale(db, at)
            if key is not None:
                if not key.strip():
                    raise DomainError(422, "INVALID_REQUEST_KEY", "请求键不能为空。")
                previous = db.scalar(
                    select(IdempotencyRecord).where(
                        IdempotencyRecord.user_id == 1,
                        IdempotencyRecord.scope == scope,
                        IdempotencyRecord.request_key == key,
                    )
                )
                if previous:
                    if previous.request_hash != digest:
                        conflict("IDEMPOTENCY_CONFLICT", "同一请求键已用于不同的请求内容。")
                    run = owned(db, AgentRun, previous.response["run_id"])
                    return False, run_view(run)
            if not config.configured:
                status, message = ERRORS["LLM_NOT_CONFIGURED"]
                raise DomainError(status, "LLM_NOT_CONFIGURED", message)
            active = db.scalar(
                select(AgentRun).where(AgentRun.user_id == 1, AgentRun.status == "running")
            )
            if active:
                raise DomainError(
                    409, "AGENT_BUSY", "已有内容正在生成，请稍后查看结果。", {"run_id": active.id}
                )
            focus.settle_active(db, at)
            snapshot = self.snapshot(db, kind, request, at)
            run = AgentRun(
                kind=kind,
                status="running",
                input_snapshot=snapshot,
                model=config.model,
                prompt_version=PROMPT_VERSIONS[kind],
                started_at=at,
            )
            db.add(run)
            db.flush()
            if key is not None:
                db.add(
                    IdempotencyRecord(
                        scope=scope,
                        request_key=key,
                        request_hash=digest,
                        response={"run_id": run.id},
                        created_at=at,
                    )
                )
            db.flush()
            return True, run_view(run)

    def finish(self, run_id, completion=None, error_code=None):
        with Session(self.engine, expire_on_commit=False) as db, db.begin():
            run = owned(db, AgentRun, run_id)
            if run.status != "running":
                return run_view(run)
            run.finished_at = self.clock()
            run.status = "failed" if error_code else "succeeded"
            run.error_code = error_code
            if completion:
                run.output = {
                    "content": completion.content,
                    "usage": completion.usage,
                    "request_id": completion.request_id,
                    "attempts": completion.attempts,
                }
            db.flush()
            return run_view(run)

    async def generate(self, kind, request, key):
        config = self.configuration()
        created, run = await run_in_threadpool(self.prepare, kind, request, key, config)
        if not created:
            if run["status"] == "running":
                raise DomainError(
                    409, "AGENT_RUNNING", "该请求正在生成，请稍后查询记录。", {"run_id": run["id"]}
                )
            if run["status"] == "failed":
                status, message = ERRORS.get(run["error_code"], ERRORS["AGENT_INTERNAL_ERROR"])
                raise DomainError(status, run["error_code"], message, {"run_id": run["id"]})
            return run
        try:
            system = (
                "仅返回 JSON 对象，message 字段用简体中文简短表示连接成功。"
                if kind == "connection_test"
                else PROMPTS.joinpath(kind + ".md").read_text(encoding="utf-8")
            )
            completion = await self.client_factory(config).generate(
                system, run["input_snapshot"], OUTPUT_MODELS[kind]
            )
            validate_content(kind, completion.content, run["input_snapshot"])
        except asyncio.CancelledError:
            await asyncio.shield(
                run_in_threadpool(self.finish, run["id"], None, "AGENT_INTERRUPTED")
            )
            raise
        except LLMFailure as exc:
            await run_in_threadpool(self.finish, run["id"], None, exc.code)
            raise DomainError(exc.status, exc.code, exc.message, {"run_id": run["id"]}) from None
        except Exception as exc:
            # Log only a type and local ID; upstream bodies can contain credentials or inputs.
            logger.error("Agent failed run=%s exception_type=%s", run["id"], type(exc).__name__)
            await run_in_threadpool(self.finish, run["id"], None, "AGENT_INTERNAL_ERROR")
            status, message = ERRORS["AGENT_INTERNAL_ERROR"]
            raise DomainError(
                status, "AGENT_INTERNAL_ERROR", message, {"run_id": run["id"]}
            ) from None
        return await run_in_threadpool(self.finish, run["id"], completion)

    def get_run(self, run_id):
        with Session(self.engine) as db, db.begin():
            self.expire_stale(db, self.clock())
            return run_view(owned(db, AgentRun, run_id))

    def list_runs(self, limit, offset):
        with Session(self.engine) as db, db.begin():
            self.expire_stale(db, self.clock())
            rows = list(
                db.scalars(
                    select(AgentRun).where(AgentRun.user_id == 1).order_by(AgentRun.id.desc())
                )
            )
            return {
                "items": [run_view(run) for run in rows[offset : offset + limit]],
                "total": len(rows),
                "limit": limit,
                "offset": offset,
            }
