import asyncio
import json
import threading
from concurrent.futures import ThreadPoolExecutor

import httpx2
import pytest
from conftest import patch, post, task
from sqlalchemy.orm import Session

from app.core.config import LLMSettings
from app.integrations.llm import LLMClient
from app.models import AgentRun

FAKE_KEY = "test-secret-never-display"


def reply(content, status=200, refusal=None, finish_reason="stop"):
    return httpx2.Response(
        status,
        headers={"x-request-id": "test-provider-request"},
        json={
            "id": "chatcmpl-test",
            "object": "chat.completion",
            "created": 1,
            "model": "gpt-6-luna",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": finish_reason,
                    "message": {
                        "role": "assistant",
                        "content": json.dumps(content, ensure_ascii=False),
                        "refusal": refusal,
                    },
                }
            ],
            "usage": {"prompt_tokens": 100, "completion_tokens": 80, "total_tokens": 180},
        },
    )


def memory_reply(payload):
    cards = json.loads(payload["messages"][1]["content"])["cards"]
    return {
        "title": "错题语境记忆",
        "entries": [
            {
                "card_id": card["card_id"],
                "word": card["word"],
                "sentence": f"She wrote the word {card['word']} in her journal.",
                "translation": "她把这个单词写在日记里。",
                "memory_tip": "将词义与每天写日记的场景联系起来。",
            }
            for card in cards
        ],
        "story": {
            "english": "She learned " + ", ".join(card["word"] for card in cards) + " in a story.",
            "chinese": "她在故事中学习并记住了这些单词。",
        },
    }


def review_reply(payload):
    facts = json.loads(payload["messages"][1]["content"])["facts"]
    return {
        "summary": "本次复盘基于已有学习记录，样本仍然有限。",
        "observations": [
            {
                "metric": "planned_count",
                "value": facts["planned_count"],
                "explanation": "已记录计划数量，可以结合实际投入继续安排。",
            }
        ],
        "hypotheses": ["任务拆分可能影响执行的连续性。"],
        "suggestions": [
            {
                "action": "下一次将一项任务拆成两个可执行步骤。",
                "basis_metrics": ["planned_count"],
                "expected_benefit": "帮助明确每轮专注的目标。",
            }
        ],
    }


def install(client, handler=None, **settings):
    calls = []
    config = LLMSettings(api_key=FAKE_KEY, _env_file=None, **settings)
    client.app.state.agents.settings_provider = lambda: config

    async def transport(request):
        assert request.url.path == "/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer " + FAKE_KEY
        payload = json.loads(request.content)
        calls.append(payload)
        if handler:
            result = handler(request, payload)
            return await result if asyncio.iscoroutine(result) else result
        return reply({"message": "连接成功"})

    async def no_delay(_):
        pass

    client.app.state.agents.client_factory = lambda cfg: LLMClient(
        cfg,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(transport)),
        sleep=no_delay,
    )
    return calls


def mistake(client, word="resilient"):
    card = post(client, "/vocabulary", {"word": word, "meaning": "有韧性的"})
    post(
        client,
        "/reviews",
        {"card_id": card["id"], "version": card["version"], "grade": 1, "answer_text": "resilant"},
    )
    return card


def plan(client):
    item = task(client, "学习任务")
    post(client, "/plans", {"task_id": item["id"], "plan_date": "2026-11-21"})
    return item


def test_not_configured_is_explicit_and_basic_modules_still_work(client):
    client.app.state.agents.settings_provider = lambda: LLMSettings(api_key="", _env_file=None)
    status = client.get("/api/v1/ai/status").json()
    assert status["configured"] is False and "api_key" not in status
    post(client, "/ai/test", {}, status=503)
    task(client)
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/v1/ai/runs").json()["total"] == 0


def test_connection_uses_real_sdk_shape_and_never_returns_key(client):
    calls = install(client)
    result = post(client, "/ai/test", {}, key="probe")
    assert result["status"] == "succeeded" and result["output"]["message"] == "连接成功"
    assert result["usage"]["total_tokens"] == 180 and result["attempts"] == 1
    assert result["provider_request_id"] == "test-provider-request"
    assert calls[0]["response_format"]["type"] == "json_schema"
    assert calls[0]["reasoning_effort"] == "none"
    assert "max_completion_tokens" in calls[0]
    status = client.get("/api/v1/ai/status").json()
    history = client.get("/api/v1/ai/runs").json()
    assert FAKE_KEY not in json.dumps([status, history])


def test_memory_workflow_reads_actual_mistakes_and_saves_snapshot(client):
    card = mistake(client)
    calls = install(client, lambda request, payload: reply(memory_reply(payload)))
    result = post(client, "/ai/memory-context", {"card_ids": [card["id"]]}, key="story")
    assert result["status"] == "succeeded"
    assert result["output"]["entries"][0]["word"] == "resilient"
    source = result["input_snapshot"]["cards"][0]
    assert source["answer_text"] == "resilant" and source["source_review_id"] == 1
    assert client.get(f"/api/v1/ai/runs/{result['id']}").json() == result
    assert post(client, "/ai/memory-context", {"card_ids": [card["id"]]}, key="story") == result
    assert len(calls) == 1
    post(client, "/ai/memory-context", {"limit": 1}, key="story", status=409)


def test_empty_or_non_mistake_input_makes_no_model_call(client):
    calls = install(client)
    post(client, "/ai/memory-context", {}, status=422)
    post(client, "/ai/memory-context", {"card_ids": [999]}, status=422)
    post(client, "/ai/learning-review", {}, status=422)
    assert calls == [] and client.get("/api/v1/ai/runs").json()["total"] == 0


def test_review_uses_real_daily_and_weekly_aggregates(client):
    first = plan(client)
    patch(client, f"/tasks/{first['id']}", {"status": "done"})
    calls = install(client, lambda request, payload: reply(review_reply(payload)))
    for period in ["daily", "weekly"]:
        result = post(client, "/ai/learning-review", {"period": period})
        assert result["input_snapshot"]["facts"]["completion_rate"] == 1
        assert result["input_snapshot"]["period_status"] == "ongoing"
        assert result["output"]["observations"][0]["value"] == 1
    assert len(calls) == 2
    assert client.get("/api/v1/tasks").json()["total"] == 1


def test_wrong_metric_value_is_rejected_and_not_published(client):
    plan(client)

    def wrong(request, payload):
        content = review_reply(payload)
        content["observations"][0]["value"] = 999
        return reply(content)

    calls = install(client, wrong)
    error = post(client, "/ai/learning-review", {}, key="bad-review", status=502)["error"]
    assert error["code"] == "LLM_INVALID_OUTPUT"
    run = client.get(f"/api/v1/ai/runs/{error['details']['run_id']}").json()
    assert run["status"] == "failed" and run["output"] is None
    assert len(calls) == 1


@pytest.mark.parametrize("change", ["missing_word", "wrong_card", "english_only"])
def test_memory_semantic_validation(client, change):
    mistake(client)

    def bad(request, payload):
        content = memory_reply(payload)
        if change == "missing_word":
            content["story"]["english"] = "She remembered everything."
        elif change == "wrong_card":
            content["entries"][0]["card_id"] = 999
        else:
            content["entries"][0]["translation"] = "English only"
        return reply(content)

    install(client, bad)
    error = post(client, "/ai/memory-context", {}, status=502)["error"]
    assert error["code"] == "LLM_INVALID_OUTPUT"


@pytest.mark.parametrize(
    "status,code,expected,retried",
    [
        (401, "invalid_api_key", "LLM_AUTH_FAILED", False),
        (403, "access_denied", "LLM_AUTH_FAILED", False),
        (404, "model_not_found", "LLM_MODEL_UNAVAILABLE", False),
        (429, "insufficient_quota", "LLM_QUOTA_EXCEEDED", False),
        (429, "rate_limit_exceeded", "LLM_RATE_LIMITED", True),
        (500, "server_error", "LLM_PROVIDER_ERROR", True),
        (400, "unsupported_parameter", "LLM_REQUEST_REJECTED", False),
    ],
)
def test_provider_errors_are_sanitized_bounded_and_persisted(
    client, status, code, expected, retried, caplog
):
    def fail(request, payload):
        return httpx2.Response(
            status,
            json={
                "error": {
                    "code": code,
                    "type": code,
                    "message": "Secret echoed by upstream: " + FAKE_KEY,
                }
            },
        )

    calls = install(client, fail)
    response_status = 503 if expected == "LLM_RATE_LIMITED" else 502
    error = post(client, "/ai/test", {}, key="failing-request", status=response_status)["error"]
    assert error["code"] == expected
    history = client.get("/api/v1/ai/runs").json()
    assert FAKE_KEY not in json.dumps([error, history]) + caplog.text
    assert len(calls) == (2 if retried else 1)
    post(client, "/ai/test", {}, key="failing-request", status=response_status)
    assert len(calls) == (2 if retried else 1)


def test_transient_error_retries_once_then_succeeds(client):
    sequence = [
        httpx2.Response(503, json={"error": {"message": "temporary"}}),
        reply({"message": "连接成功"}),
    ]
    calls = install(client, lambda request, payload: sequence.pop(0))
    result = post(client, "/ai/test", {})
    assert result["attempts"] == 2 and len(calls) == 2


@pytest.mark.parametrize("timeout", [False, True])
def test_network_errors_have_specific_chinese_messages(client, timeout):
    def fail(request, payload):
        error = httpx2.ReadTimeout if timeout else httpx2.ConnectError
        raise error("fake network failure", request=request)

    calls = install(client, fail, max_retries=0)
    result = post(client, "/ai/test", {}, status=504 if timeout else 502)
    assert result["error"]["code"] == ("LLM_TIMEOUT" if timeout else "LLM_CONNECTION_FAILED")
    assert len(calls) == 1


@pytest.mark.parametrize(
    "refusal,reason,code",
    [
        ("No", "stop", "LLM_REFUSED"),
        (None, "length", "LLM_OUTPUT_TRUNCATED"),
        (None, "content_filter", "LLM_REFUSED"),
    ],
)
def test_refusals_and_truncated_output_are_not_treated_as_success(client, refusal, reason, code):
    calls = install(
        client,
        lambda request, payload: reply(
            {"message": "连接成功"}, refusal=refusal, finish_reason=reason
        ),
    )
    result = post(client, "/ai/test", {}, status=502)
    assert result["error"]["code"] == code and len(calls) == 1


def test_compatible_json_mode_and_optional_parameters(client):
    calls = install(
        client, response_format="json_object", reasoning_effort=None, token_limit_field="max_tokens"
    )
    post(client, "/ai/test", {})
    assert calls[0]["response_format"] == {"type": "json_object"}
    assert "reasoning_effort" not in calls[0] and "max_tokens" in calls[0]


def test_database_is_released_while_model_waits_and_repeated_request_is_not_sent(client):
    plan(client)
    entered, release = threading.Event(), threading.Event()

    async def wait(request, payload):
        entered.set()
        await asyncio.to_thread(release.wait, 8)
        return reply(review_reply(payload))

    calls = install(client, wait)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(
            client.post,
            "/api/v1/ai/learning-review",
            json={},
            headers={"Idempotency-Key": "concurrent"},
        )
        try:
            assert entered.wait(3)
            repeated = post(client, "/ai/learning-review", {}, key="concurrent", status=409)
            assert repeated["error"]["code"] == "AGENT_RUNNING"
            post(client, "/ai/test", {}, status=409)
            plan(client)  # Must commit successfully before the external model is released.
            assert client.get("/api/v1/reports/daily").json()["planned_count"] == 2
        finally:
            release.set()
        result = future.result(timeout=5)
    assert result.status_code == 201 and len(calls) == 1
    assert result.json()["input_snapshot"]["facts"]["planned_count"] == 1


def test_stale_generation_can_be_inspected_after_restart(client, clock):
    with Session(client.app.state.engine) as db, db.begin():
        run = AgentRun(
            kind="connection_test",
            status="running",
            input_snapshot={},
            model="test",
            prompt_version="test",
            started_at=clock() - 200000,
        )
        db.add(run)
        db.flush()
        run_id = run.id
    result = client.get(f"/api/v1/ai/runs/{run_id}").json()
    assert result["status"] == "failed" and result["error_code"] == "AGENT_INTERRUPTED"


def test_invalid_configuration_is_not_echoed_to_client(client):
    def bad_config():
        raise ValueError(FAKE_KEY)

    client.app.state.agents.settings_provider = bad_config
    response = client.get("/api/v1/ai/status")
    assert response.json()["configured"] is False and FAKE_KEY not in response.text
    post(client, "/ai/test", {}, status=503)


def test_future_and_incompatible_periods_are_rejected(client):
    install(client)
    post(client, "/ai/learning-review", {"period": "daily", "date": "9999-12-31"}, status=422)
    post(client, "/ai/learning-review", {"period": "weekly", "date": "2026-11-21"}, status=422)
    post(client, "/ai/memory-context", {"card_ids": [1, 1]}, status=422)


def test_base_url_rejects_embedded_credentials_and_insecure_remote_http():
    for url in [
        "https://user:secret@example.com/v1",
        "http://example.com/v1",
        "https://api.openai.com/v1?key=secret",
    ]:
        with pytest.raises(ValueError):
            LLMSettings(base_url=url, _env_file=None)
    assert LLMSettings(base_url="http://127.0.0.1:8080/v1", _env_file=None).base_url.endswith("/v1")


def test_overall_timeout_interrupts_a_waiting_provider_and_saves_failure(client):
    async def slow(request, payload):
        await asyncio.sleep(5)
        return reply({"message": "连接成功"})

    calls = install(client, slow, total_timeout_seconds=1, max_retries=0)
    result = post(client, "/ai/test", {}, status=504)
    assert result["error"]["code"] == "LLM_TIMEOUT" and len(calls) == 1
    run = client.get(f"/api/v1/ai/runs/{result['error']['details']['run_id']}").json()
    assert run["status"] == "failed" and run["output"] is None


def test_local_configuration_can_be_reloaded_without_restarting(client, tmp_path):
    path = tmp_path / ".env"
    path.write_text("LLM_API_KEY=\nLLM_MODEL=gpt-6-luna\n", encoding="utf-8")
    client.app.state.agents.settings_provider = lambda: LLMSettings(_env_file=path)
    assert client.get("/api/v1/ai/status").json()["configured"] is False
    path.write_text(f"LLM_API_KEY={FAKE_KEY}\nLLM_MODEL=gpt-6-luna\n", encoding="utf-8")
    result = client.get("/api/v1/ai/status")
    assert result.json()["configured"] is True and FAKE_KEY not in result.text


def test_model_output_must_be_a_valid_json_object(client):
    calls = install(client, lambda request, payload: reply("not a structured object"))
    result = post(client, "/ai/test", {}, status=502)
    assert result["error"]["code"] == "LLM_INVALID_OUTPUT" and len(calls) == 1
