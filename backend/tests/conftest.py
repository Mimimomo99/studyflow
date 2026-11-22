from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


class Clock:
    def __init__(self):
        self.set("2026-11-21T09:00:00+08:00")

    def __call__(self):
        return self.value

    def set(self, value):
        self.value = int(datetime.fromisoformat(value).astimezone(UTC).timestamp() * 1000)

    def advance(self, seconds):
        self.value += int(seconds * 1000)


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def settings(tmp_path):
    return Settings(database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}", _env_file=None)


@pytest.fixture
def client(settings, clock):
    with TestClient(create_app(settings, clock)) as session:
        yield session


def post(client, path, data, status=201, key=None):
    headers = {"Idempotency-Key": key} if key else {}
    response = client.post(f"/api/v1{path}", json=data, headers=headers)
    assert response.status_code == status, response.text
    return response.json()


def task(client, title="Learn", **kwargs):
    return post(client, "/tasks", {"title": title, **kwargs})


def patch(client, path, data, status=200):
    response = client.patch(f"/api/v1{path}", json=data)
    assert response.status_code == status, response.text
    return response.json()
