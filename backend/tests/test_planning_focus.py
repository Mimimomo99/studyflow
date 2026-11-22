from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import patch, post, task
from fastapi.testclient import TestClient

from app.main import create_app


def test_full_task_focus_report_loop(client, clock):
    goal = task(client, "IELTS", kind="goal")
    phase = task(client, "Words", kind="phase", parent_id=goal["id"])
    leaf = task(client, "Review 30 words", parent_id=phase["id"], estimated_seconds=1500)
    plan = post(client, "/plans", {"task_id": leaf["id"], "plan_date": "2026-11-21"})
    session = post(
        client,
        "/focus-sessions",
        {"task_id": leaf["id"], "plan_id": plan["id"], "target_seconds": 60},
    )
    clock.advance(60)
    done = post(client, f"/focus-sessions/{session['id']}/complete", {}, status=200)
    assert done["elapsed_ms"] == 60000
    assert client.get(f"/api/v1/tasks/{leaf['id']}").json()["status"] == "in_progress"
    patch(client, f"/tasks/{leaf['id']}", {"status": "done"})
    report = client.get("/api/v1/reports/daily?date=2026-11-21").json()
    assert (report["focus_ms"], report["completed_pomodoros"], report["completion_rate"]) == (
        60000,
        1,
        1.0,
    )
    assert client.get(f"/api/v1/tasks/{goal['id']}").json()["progress"] == 1


def test_pause_resume_and_interrupt_preserve_only_active_time(client, clock):
    leaf = task(client)
    session = post(client, "/focus-sessions", {"task_id": leaf["id"], "target_seconds": 120})
    clock.advance(20.5)
    post(client, f"/focus-sessions/{session['id']}/pause", {}, status=200)
    clock.advance(500)
    active = client.get("/api/v1/focus-sessions/active").json()["session"]
    assert active["status"] == "paused" and active["elapsed_ms"] == 20500
    post(client, f"/focus-sessions/{session['id']}/resume", {}, status=200)
    clock.advance(10)
    stopped = post(client, f"/focus-sessions/{session['id']}/interrupt", {}, status=200)
    assert stopped["elapsed_ms"] == 30500
    report = client.get("/api/v1/reports/daily").json()
    assert report["focus_ms"] == 30500 and report["completed_pomodoros"] == 0


def test_overdue_timer_is_capped_and_survives_restart(client, clock, settings):
    leaf = task(client)
    session = post(client, "/focus-sessions", {"task_id": leaf["id"], "target_seconds": 60})
    clock.advance(3600)
    with TestClient(create_app(settings, clock)) as reopened:
        assert reopened.get("/api/v1/focus-sessions/active").json()["session"] is None
        state = reopened.get(f"/api/v1/focus-sessions/{session['id']}").json()
        assert state["elapsed_ms"] == 60000
        assert state["ended_at"] == session["started_at"] + 60000
        assert reopened.get("/api/v1/reports/daily").json()["completed_pomodoros"] == 1


def test_timer_does_not_complete_early_or_allow_parallel_session(client):
    a, b = task(client), task(client, "Other")
    session = post(client, "/focus-sessions", {"task_id": a["id"], "target_seconds": 60})
    post(client, f"/focus-sessions/{session['id']}/complete", {}, status=409)
    post(client, "/focus-sessions", {"task_id": b["id"], "target_seconds": 60}, status=409)
    patch(client, f"/tasks/{a['id']}", {"status": "done"}, status=409)


def test_focus_split_at_local_midnight(client, clock):
    clock.set("2026-11-21T23:59:30+08:00")
    leaf = task(client)
    post(client, "/focus-sessions", {"task_id": leaf["id"], "target_seconds": 120})
    clock.advance(120)
    old = client.get("/api/v1/reports/daily?date=2026-11-21").json()
    new = client.get("/api/v1/reports/daily?date=2026-11-22").json()
    assert old["focus_ms"] == 30000 and old["completed_pomodoros"] == 0
    assert new["focus_ms"] == 90000 and new["completed_pomodoros"] == 1


def test_start_is_idempotent_and_changed_request_is_rejected(client):
    leaf = task(client)
    payload = {"task_id": leaf["id"], "target_seconds": 60}
    a = post(client, "/focus-sessions", payload, key="one-session")
    b = post(client, "/focus-sessions", payload, key="one-session")
    assert a == b
    post(
        client, "/focus-sessions", {**payload, "target_seconds": 120}, key="one-session", status=409
    )
    assert client.get("/api/v1/focus-sessions").json()["total"] == 1


def test_parallel_starts_have_one_winner(client):
    ids = [task(client, str(i))["id"] for i in range(2)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(
            pool.map(
                lambda task_id: (
                    client.post(
                        "/api/v1/focus-sessions", json={"task_id": task_id, "target_seconds": 60}
                    ).status_code
                ),
                ids,
            )
        )
    assert sorted(codes) == [201, 409]


def test_goal_progress_preserves_phase_average(client):
    goal = task(client, "Goal", kind="goal")
    a = task(client, "A", kind="phase", parent_id=goal["id"])
    b = task(client, "B", kind="phase", parent_id=goal["id"])
    task(client, "Empty", kind="phase", parent_id=goal["id"])
    first = task(client, parent_id=a["id"])
    task(client, parent_id=b["id"])
    task(client, parent_id=b["id"])
    patch(client, f"/tasks/{first['id']}", {"status": "done"})
    result = client.get(f"/api/v1/tasks/{goal['id']}").json()
    assert result["progress"] == 0.5
    assert result["task_progress"] == pytest.approx(1 / 3)


def test_bad_hierarchy_and_archived_ancestors_are_rejected(client):
    goal = task(client, "Goal", kind="goal")
    phase = task(client, kind="phase", parent_id=goal["id"])
    leaf = task(client, parent_id=phase["id"])
    patch(client, f"/tasks/{goal['id']}", {"parent_id": phase["id"]}, status=409)
    patch(client, f"/tasks/{phase['id']}", {"parent_id": phase["id"]}, status=409)
    patch(client, f"/tasks/{goal['id']}", {"archived": True})
    post(client, "/focus-sessions", {"task_id": leaf["id"]}, status=409)
    assert client.get("/api/v1/tasks").json()["total"] == 0


def test_reschedule_preserves_original_denominator_and_snapshots(client, clock):
    leaf = task(client, "Original")
    plan = post(client, "/plans", {"task_id": leaf["id"], "plan_date": "2026-11-21"})
    patch(client, f"/tasks/{leaf['id']}", {"title": "Edited"})
    result = post(
        client, f"/plans/{plan['id']}/reschedule", {"plan_date": "2026-11-22"}, status=200
    )
    assert result["previous"]["title_snapshot"] == "Original"
    assert result["plan"]["title_snapshot"] == "Edited"
    clock.advance(86400)
    patch(client, f"/tasks/{leaf['id']}", {"status": "done"})
    old = client.get("/api/v1/reports/daily?date=2026-11-21").json()
    assert old["planned_count"] == 1 and old["completion_rate"] == 0
    assert old["cancelled_count"] == 1
    assert client.get("/api/v1/reports/daily").json()["completion_rate"] == 1


def test_late_completion_does_not_rewrite_historical_success(client, clock):
    leaf = task(client)
    post(client, "/plans", {"task_id": leaf["id"], "plan_date": "2026-11-21"})
    clock.advance(86400)
    patch(client, f"/tasks/{leaf['id']}", {"status": "done"})
    report = client.get("/api/v1/reports/daily?date=2026-11-21").json()
    assert report["completion_rate"] == 0
    patch(client, f"/tasks/{leaf['id']}", {"status": "todo"}, status=409)
    post(client, "/plans", {"task_id": leaf["id"], "plan_date": "2026-11-20"}, status=409)


def test_plan_link_must_match_task_and_cannot_start_in_future(client):
    a, b = task(client), task(client)
    plan = post(client, "/plans", {"task_id": a["id"], "plan_date": "2026-11-22"})
    for task_id in [a["id"], b["id"]]:
        post(client, "/focus-sessions", {"task_id": task_id, "plan_id": plan["id"]}, status=409)


@pytest.mark.parametrize("body", [{"title": " "}, {"title": None}, {"estimated_seconds": -1}])
def test_patch_validation_never_reaches_database(client, body):
    leaf = task(client)
    patch(client, f"/tasks/{leaf['id']}", body, status=422)


def test_default_focus_duration_uses_migrated_or_edited_settings(client, clock):
    patch(client, "/settings", {"focus_seconds": 60})
    leaf = task(client)
    session = post(client, "/focus-sessions", {"task_id": leaf["id"]})
    assert session["target_seconds"] == 60
    clock.advance(60)
    assert client.get("/api/v1/reports/daily").json()["completed_pomodoros"] == 1


def test_derived_container_status_filters_match_detail(client):
    goal = task(client, "Goal", kind="goal")
    phase = task(client, kind="phase", parent_id=goal["id"])
    leaf = task(client, parent_id=phase["id"])
    patch(client, f"/tasks/{leaf['id']}", {"status": "done"})
    rows = client.get("/api/v1/tasks?kind=goal&status=done").json()
    assert rows["total"] == 1 and rows["items"][0]["id"] == goal["id"]


def test_failed_reschedule_rolls_back_original_plan(client):
    leaf = task(client)
    plan = post(client, "/plans", {"task_id": leaf["id"], "plan_date": "2026-11-21"})
    post(client, f"/plans/{plan['id']}/reschedule", {"plan_date": "2026-11-20"}, status=409)
    current = client.get("/api/v1/plans?date=2026-11-21").json()["items"][0]
    assert current["status"] == "planned" and current["cancelled_at"] is None
