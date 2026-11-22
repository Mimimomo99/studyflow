import math
import unicodedata
from datetime import timedelta

from sqlalchemy import select

from app.core.errors import conflict
from app.models import FocusSession, ReviewLog, VocabularyCard
from app.services.common import day_bounds, local_day, owned, record_view, user

SCHEDULER_VERSION = "sm2-adapted-v1"
STATE_FIELDS = (
    "ease_factor",
    "interval_days",
    "repetitions",
    "due_at",
    "last_reviewed_at",
    "last_scheduled_date",
    "version",
)


def create_card(db, data, at):
    key = unicodedata.normalize("NFKC", data.word).casefold()
    card = VocabularyCard(**data.model_dump(), word_key=key, due_at=at, created_at=at)
    db.add(card)
    db.flush()
    return record_view(card)


def patch_card(db, card_id, data):
    card = owned(db, VocabularyCard, card_id)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(card, key, value)
    card.version += 1
    db.flush()
    return record_view(card)


def review(db, data, at):
    card = owned(db, VocabularyCard, data.card_id)
    if card.version != data.version:
        conflict("CARD_VERSION_CONFLICT", "该单词已在另一页面更新，请刷新复习队列。")
    if data.focus_session_id is not None:
        session = owned(db, FocusSession, data.focus_session_id)
        if session.status != "running":
            conflict("FOCUS_NOT_RUNNING", "复习只能关联正在运行的专注会话。")
    before = {name: getattr(card, name) for name in STATE_FIELDS}
    zone = user(db).timezone
    today = local_day(at, zone).isoformat()
    practice = card.last_scheduled_date == today or at < card.due_at
    if data.grade < 3:
        # Adaptation: failures reduce ease and reset the long-term schedule.
        card.ease_factor = max(
            1.3, card.ease_factor + 0.1 - (5 - data.grade) * (0.08 + (5 - data.grade) * 0.02)
        )
        card.repetitions, card.interval_days = 0, 1
        card.due_at = day_bounds(local_day(at, zone) + timedelta(days=1), zone)[0]
        card.last_scheduled_date = today
    elif not practice:
        interval = (
            1
            if card.repetitions == 0
            else 6
            if card.repetitions == 1
            else math.ceil(card.interval_days * card.ease_factor)
        )
        # Keep intervals bounded so stored timestamps remain representable.
        card.interval_days = min(interval, 3650)
        card.repetitions += 1
        card.ease_factor = max(
            1.3, card.ease_factor + 0.1 - (5 - data.grade) * (0.08 + (5 - data.grade) * 0.02)
        )
        card.due_at = day_bounds(local_day(at, zone) + timedelta(days=card.interval_days), zone)[0]
        card.last_scheduled_date = today
    card.last_reviewed_at = at
    card.version += 1
    after = {name: getattr(card, name) for name in STATE_FIELDS}
    log = ReviewLog(
        card_id=card.id,
        focus_session_id=data.focus_session_id,
        grade=data.grade,
        answer_text=data.answer_text,
        elapsed_ms=data.elapsed_ms,
        reviewed_at=at,
        is_practice=practice,
        before_state=before,
        after_state=after,
        scheduler_version=SCHEDULER_VERSION,
    )
    db.add(log)
    db.flush()
    return {"review": record_view(log), "card": record_view(card)}


def mistakes(db, ever_failed=False):
    logs = list(
        db.scalars(
            select(ReviewLog)
            .join(VocabularyCard)
            .where(VocabularyCard.user_id == 1)
            .order_by(ReviewLog.reviewed_at.desc(), ReviewLog.id.desc())
        )
    )
    seen, result = set(), []
    for log in logs:
        if log.card_id in seen:
            continue
        if ever_failed:
            if log.grade >= 3:
                continue
        seen.add(log.card_id)
        if log.grade < 3:
            card = owned(db, VocabularyCard, log.card_id)
            result.append({"card": record_view(card), "review": record_view(log)})
    return result
