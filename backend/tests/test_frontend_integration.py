from conftest import patch, post
from fastapi.testclient import TestClient

from app.main import create_app


def test_task_and_plan_are_saved_atomically(client):
    item = post(client, "/tasks", {"title": "从界面安排任务", "plan_date": "2026-11-21"})
    assert item["scheduled_plan"]["plan_date"] == "2026-11-21"
    updated = patch(client, f"/tasks/{item['id']}", {"title": "改名", "plan_date": "2026-11-22"})
    assert updated["scheduled_plan"]["plan_date"] == "2026-11-22"
    past = client.get("/api/v1/plans?date=2026-11-21").json()["items"][0]
    assert past["title_snapshot"] == "从界面安排任务" and past["status"] == "cancelled"


def test_invalid_schedule_rolls_back_task_creation_or_edits(client):
    post(client, "/tasks", {"title": "不应保存", "plan_date": "2026-11-20"}, status=409)
    assert client.get("/api/v1/tasks").json()["total"] == 0
    item = post(client, "/tasks", {"title": "原名", "plan_date": "2026-11-21"})
    patch(
        client, f"/tasks/{item['id']}", {"title": "不应保存", "plan_date": "2026-11-20"}, status=409
    )
    assert client.get(f"/api/v1/tasks/{item['id']}").json()["title"] == "原名"


def test_website_does_not_serve_env_files(client):
    for path in ["/.env", "/assets/../.env", "/data/studyflow.db"]:
        assert client.get(path).status_code == 404


def test_built_frontend_and_assets_are_served_without_exposing_other_files(settings, tmp_path):
    dist = tmp_path / "dist"
    assets = dist / "assets"
    assets.mkdir(parents=True)
    (dist / "index.html").write_text('<html lang="zh-CN">学习总览</html>', encoding="utf-8")
    (assets / "app.js").write_text("console.info('ready')", encoding="utf-8")
    (dist / ".env").write_text("DO_NOT_SERVE=private", encoding="utf-8")
    with TestClient(create_app(settings.model_copy(update={"frontend_dist": dist}))) as session:
        page = session.get("/")
        assert page.status_code == 200 and "学习总览" in page.text
        assert page.headers["content-language"] == "zh-CN"
        assert page.headers["cache-control"] == "no-cache"
        assert session.get("/assets/app.js").status_code == 200
        assert session.get("/.env").status_code == 404
        assert session.get("/assets/../.env").status_code == 404
        assert session.get("/api/v1/settings").status_code == 200


def test_unbuilt_frontend_falls_back_to_local_docs(settings, tmp_path):
    config = settings.model_copy(update={"frontend_dist": tmp_path / "not-built"})
    with TestClient(create_app(config)) as session:
        response = session.get("/", follow_redirects=False)
        assert response.status_code == 307 and response.headers["location"] == "/docs"
