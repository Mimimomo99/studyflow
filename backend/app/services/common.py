import hashlib
import json
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.core.errors import DomainError, conflict
from app.models import IdempotencyRecord, User


def record_view(record):
    return {column.name: getattr(record, column.name) for column in record.__table__.columns}


def owned(db, model, record_id):
    item = db.get(model, record_id)
    if item is None or getattr(item, "user_id", 1) != 1:
        raise DomainError(404, "NOT_FOUND", "记录不存在。")
    return item


def user(db):
    return owned(db, User, 1)


def local_day(at: int, timezone: str) -> date:
    return datetime.fromtimestamp(at / 1000, UTC).astimezone(ZoneInfo(timezone)).date()


def day_bounds(day: date, timezone: str):
    zone = ZoneInfo(timezone)
    start = datetime.combine(day, time.min, zone)
    end = datetime.combine(day + timedelta(days=1), time.min, zone)
    return int(start.timestamp() * 1000), int(end.timestamp() * 1000)


def idempotent(db, scope, key, payload, at, action):
    if key is None:
        return action()
    if not key.strip():
        raise DomainError(422, "INVALID_REQUEST_KEY", "请求键不能为空。")
    digest = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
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
        return previous.response
    result = action()
    db.add(
        IdempotencyRecord(
            scope=scope, request_key=key, request_hash=digest, response=result, created_at=at
        )
    )
    db.flush()
    return result
