import importlib.util
import sqlite3
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "studyflow_manage", Path(__file__).resolve().parents[2] / "scripts/manage.py"
)
manage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(manage)


def test_backup_includes_live_uncheckpointed_wal_and_preserves_source(tmp_path):
    source = tmp_path / "live.db"
    with sqlite3.connect(source) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA wal_autocheckpoint=0")
        db.execute("CREATE TABLE records (value TEXT)")
        db.execute("INSERT INTO records VALUES ('第一条')")
        db.commit()
        db.execute("INSERT INTO records VALUES ('第二条')")
        db.commit()
        destination = manage.backup_sqlite(source, tmp_path / "snapshot.db")
        with sqlite3.connect(destination) as snapshot:
            assert snapshot.execute("SELECT value FROM records").fetchall() == [
                ("第一条",),
                ("第二条",),
            ]
            assert snapshot.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("SELECT count(*) FROM records").fetchone()[0] == 2
        with pytest.raises(FileExistsError):
            manage.backup_sqlite(source, source)
        with pytest.raises(FileExistsError):
            manage.backup_sqlite(source, destination)


@pytest.mark.parametrize("instance,pid", [("another-project", 123), (manage.INSTANCE, 999)])
def test_stop_never_kills_a_different_project_or_reused_pid(monkeypatch, instance, pid):
    monkeypatch.setattr(manage, "read_json", lambda _: {"instance": manage.INSTANCE, "pid": 123})
    monkeypatch.setattr(manage, "listening", lambda _: True)
    monkeypatch.setattr(
        manage,
        "health",
        lambda _: {"service": "studyflow", "status": "ok", "instance": instance, "pid": pid},
    )
    killed = []
    monkeypatch.setattr(manage.os, "kill", lambda *args: killed.append(args))
    with pytest.raises(manage.SetupError):
        manage.stop(8000)
    assert not killed


def test_health_supplies_process_identity_without_local_paths(client):
    result = client.get("/health").json()
    assert result["instance"] == manage.INSTANCE
    assert isinstance(result["pid"], int)
    assert "\\Users\\" not in str(result) and ":///" not in str(result)
