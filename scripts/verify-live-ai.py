"""Explicit live API check, using synthetic records in a temporary database.

Run from the project root with .venv/Scripts/python.exe scripts/verify-live-ai.py.
This command uses the locally configured key and may consume a small API allowance.
"""

import json
import logging
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import LLMSettings, Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.common import local_day  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


class CheckFailure(Exception):
    pass


class TestClock:
    def __init__(self):
        self.value = time.time_ns() // 1_000_000

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds * 1000


def main():
    # Do not enable request-body or authorization-header debug logging.
    for name in ["openai", "httpx2", "httpcore2"]:
        logging.getLogger(name).setLevel(logging.WARNING)
    report = {
        "checked_at": datetime.now(UTC).isoformat(),
        "source": "live_model_api",
        "data": "synthetic_isolated_database",
        "checks": [],
        "status": "running",
    }
    config = None
    try:
        config = LLMSettings()
        if not config.configured:
            raise CheckFailure("本地 API Key 尚未配置。")
        # No automatic paid retries: stop after the first failed check.
        config = config.model_copy(update={"max_retries": 0})
        report["model"] = config.model
        clock = TestClock()
        with TemporaryDirectory(prefix="studyflow-live-") as directory:
            settings = Settings(
                database_url=f"sqlite:///{(Path(directory) / 'check.db').as_posix()}",
                _env_file=None,
            )
            app = create_app(settings, clock, llm_settings=config)
            with TestClient(app, raise_server_exceptions=False) as client:

                def post(path, body, expected=201):
                    response = client.post("/api/v1" + path, json=body)
                    if response.status_code != expected:
                        raise CheckFailure("测试样例准备失败，请检查本地接口。")
                    return response.json()

                def check(name, path, body):
                    started = time.monotonic()
                    response = client.post(
                        "/api/v1" + path,
                        json=body,
                        headers={"Idempotency-Key": "live-" + name},
                    )
                    result = response.json()
                    entry = {
                        "name": name,
                        "http_status": response.status_code,
                        "elapsed_seconds": round(time.monotonic() - started, 2),
                    }
                    report["checks"].append(entry)
                    if response.status_code != 201:
                        error = result.get("error", {})
                        entry.update(
                            status="failed",
                            error_code=error.get("code"),
                            message=error.get("message", "接口返回非成功状态。"),
                        )
                        print(json.dumps(entry, ensure_ascii=False), flush=True)
                        raise CheckFailure(entry["message"])
                    entry.update(
                        status=result["status"],
                        output=result["output"],
                        usage=result["usage"],
                        attempts=result["attempts"],
                        provider_request_id=result["provider_request_id"],
                    )
                    replay = client.post(
                        "/api/v1" + path,
                        json=body,
                        headers={"Idempotency-Key": "live-" + name},
                    )
                    if replay.status_code != 201 or replay.json() != result:
                        raise CheckFailure("请求重放未复用原结果。")
                    entry["idempotent_replay"] = True
                    print(
                        json.dumps(
                            {
                                key: entry[key]
                                for key in [
                                    "name",
                                    "status",
                                    "elapsed_seconds",
                                    "usage",
                                    "attempts",
                                    "idempotent_replay",
                                ]
                            },
                            ensure_ascii=False,
                        ),
                        flush=True,
                    )
                    return result

                check("connection", "/ai/test", {})
                task = post(
                    "/tasks",
                    {
                        "title": "合成联调样例：复习两个测试单词",
                        "estimated_seconds": 60,
                    },
                )
                plan = post(
                    "/plans",
                    {
                        "task_id": task["id"],
                        "plan_date": local_day(clock(), "Asia/Shanghai").isoformat(),
                    },
                )
                session = post(
                    "/focus-sessions",
                    {
                        "task_id": task["id"],
                        "plan_id": plan["id"],
                        "target_seconds": 60,
                    },
                )
                cards = []
                for word, meaning, answer in [
                    ("resilient", "有韧性的；能够迅速恢复的", "resiliant"),
                    ("meticulous", "一丝不苟的；细致的", "meticulus"),
                ]:
                    card = post("/vocabulary", {"word": word, "meaning": meaning})
                    cards.append(card["id"])
                    post(
                        "/reviews",
                        {
                            "card_id": card["id"],
                            "version": card["version"],
                            "grade": 1,
                            "answer_text": answer,
                            "focus_session_id": session["id"],
                        },
                    )
                # Simulated elapsed time is fixture data, never a personal study record.
                clock.advance(60)
                post(f"/focus-sessions/{session['id']}/complete", {}, expected=200)
                response = client.patch(f"/api/v1/tasks/{task['id']}", json={"status": "done"})
                if response.status_code != 200:
                    raise CheckFailure("合成任务无法标记完成。")
                check("memory", "/ai/memory-context", {"card_ids": cards})
                check("daily_review", "/ai/learning-review", {"period": "daily"})
                check("weekly_review", "/ai/learning-review", {"period": "weekly"})
                report["unique_run_count"] = client.get("/api/v1/ai/runs").json()["total"]
                if report["unique_run_count"] != 4:
                    raise CheckFailure("生成记录数量异常。")
        report["status"] = "passed"
    except CheckFailure as exc:
        report["status"], report["message"] = "failed", str(exc)
    except Exception as exc:  # noqa: BLE001 - redact third-party exceptions at the CLI boundary.
        # Do not print exception bodies, which may contain configuration values.
        report["status"] = "failed"
        report["message"] = "验证过程遇到本地异常：" + type(exc).__name__
    destination = ROOT / "data" / "live-checks"
    destination.mkdir(parents=True, exist_ok=True)
    file = destination / (datetime.now(UTC).strftime("%Y%m%d-%H%M%S") + ".json")
    serialized = json.dumps(report, ensure_ascii=False, indent=2)
    if config and config.configured:
        serialized = serialized.replace(config.api_key.get_secret_value().strip(), "[REDACTED]")
    file.write_text(serialized + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": report["status"],
                "report": str(file),
                "message": report.get("message", "四项真实接口检查通过。"),
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
