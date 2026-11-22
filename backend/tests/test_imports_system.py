import copy

from conftest import patch, post, task
from sqlalchemy import inspect, text

from app.core.config import ROOT, Settings


def shiguang_backup():
    # Synthetic contract fixture derived from legacy app.js; contains no user records.
    return {
        "version": 1,
        "goals": [
            {
                "id": "g1",
                "name": "English",
                "archived": False,
                "startDate": "2026-11-01",
                "timeType": "duration",
                "duration": 3,
                "phases": [
                    {
                        "id": "p1",
                        "name": "Words",
                        "tasks": [
                            {
                                "id": "t1",
                                "name": "Old completed task",
                                "done": True,
                                "date": "2026-11-20",
                                "priority": "高",
                                "notes": "Preserve me",
                            },
                            {"id": "t2", "name": "Inbox", "done": False, "date": ""},
                        ],
                    }
                ],
            }
        ],
    }


def pomodoro_backup():
    return {
        "settings": {
            "focusMinutes": 25,
            "restMinutes": 5,
            "theme": "light",
            "hotkey": "Ctrl+Alt+P",
            "alwaysOnTop": True,
        },
        "stats": {"2026-11-20": {"count": 2, "durationMs": 3000000}},
    }


def test_shiguang_migration_preserves_hierarchy_and_unknown_completion(client):
    backup = shiguang_backup()
    result = post(client, "/imports/shiguang", backup)
    assert result["created_nodes"] == 4
    assert post(client, "/imports/shiguang", backup)["skipped_existing_nodes"] == 4
    rows = client.get("/api/v1/tasks?include_archived=true").json()["items"]
    root = next(t for t in rows if t["kind"] == "goal")
    assert root["legacy_metadata"]["duration"] == 3
    imported = next(t for t in rows if t["source_key"] == "shiguang:task:t1")
    assert imported["completed_at"] is None and imported["priority"] == "high"
    report = client.get("/api/v1/reports/daily?date=2026-11-20").json()
    assert report["completion_time_unknown_count"] == 1
    assert report["completion_rate"] is None
    assert report["focus_ms"] == 0


def test_invalid_backup_rejected_before_any_partial_import(client):
    bad = shiguang_backup()
    bad["goals"][0]["phases"][0]["tasks"][1]["date"] = "2026-02-30"
    post(client, "/imports/shiguang", bad, status=422)
    assert client.get("/api/v1/tasks").json()["total"] == 0
    duplicate = copy.deepcopy(shiguang_backup())
    duplicate["goals"][0]["phases"][0]["tasks"][1]["id"] = "t1"
    post(client, "/imports/shiguang", duplicate, status=422)


def test_pomodoro_import_replaces_absolute_totals_and_keeps_provenance(client):
    backup = pomodoro_backup()
    post(client, "/imports/pomodoro", backup)
    post(client, "/imports/pomodoro", backup)
    report = client.get("/api/v1/reports/daily?date=2026-11-20").json()
    assert report["focus_ms"] == 3000000 and report["total_pomodoros"] == 2
    assert report["tracked_focus_ms"] == 0
    assert report["legacy_attribution"] == "completion_day_only"
    assert client.get("/api/v1/focus-sessions").json()["total"] == 0
    assert client.get("/api/v1/settings").json()["legacy_settings"]["alwaysOnTop"] is True
    backup["stats"]["2026-11-20"]["count"] = 3
    post(client, "/imports/pomodoro", backup)
    assert client.get("/api/v1/reports/daily?date=2026-11-20").json()["total_pomodoros"] == 3


def test_weekly_rates_are_weighted_by_counts(client):
    post(client, "/imports/shiguang", shiguang_backup())
    post(client, "/imports/pomodoro", pomodoro_backup())
    first = task(client)
    second = task(client)
    for item in [first, second]:
        post(client, "/plans", {"task_id": item["id"], "plan_date": "2026-11-21"})
    patch(client, f"/tasks/{first['id']}", {"status": "done"})
    week = client.get("/api/v1/reports/weekly?week_start=2026-11-16").json()
    assert week["totals"]["planned_count"] == 3
    assert week["totals"]["completion_rate"] is None  # one imported timestamp is unknown
    assert week["totals"]["focus_ms"] == 3000000 and len(week["days"]) == 7


def test_schema_is_migrated_and_foreign_keys_enabled(client):
    engine = client.app.state.engine
    assert len(inspect(engine).get_table_names()) == 11  # 10 business tables + alembic_version
    with engine.connect() as connection:
        assert connection.scalar(text("PRAGMA foreign_keys")) == 1
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0001"


def test_errors_are_structured_and_include_request_id(client):
    for path in ["/api/v1/tasks/9999", "/missing"]:
        response = client.get(path)
        assert response.status_code == 404
        assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]
    response = client.post("/api/v1/tasks", json={"title": " ", "unexpected": "data"})
    assert response.status_code == 422 and response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_settings_timezone_validation_and_history_lock(client):
    patch(client, "/settings", {"timezone": "invalid/timezone"}, status=422)
    leaf = task(client)
    post(client, "/plans", {"task_id": leaf["id"], "plan_date": "2026-11-21"})
    patch(client, "/settings", {"timezone": "UTC"}, status=409)


def test_empty_reports_have_no_invented_percentages(client):
    report = client.get("/api/v1/reports/daily").json()
    assert report["completion_rate"] is None and report["review_accuracy"] is None
    assert report["focus_ms"] == 0


def test_root_opens_api_documentation_and_health_identifies_service(client):
    response = client.get("/", follow_redirects=False)
    if (client.app.state.frontend_dist / "index.html").is_file():
        assert response.status_code == 200 and 'lang="zh-CN"' in response.text
    else:
        assert response.status_code == 307 and response.headers["location"] == "/docs"
    assert client.get("/").status_code == 200
    assert client.get("/health").json()["service"] == "studyflow"


def test_database_path_is_independent_of_working_directory():
    settings = Settings(database_url="sqlite:///./data/relative.db", _env_file=None)
    assert str(ROOT / "data" / "relative.db") in settings.database_url
