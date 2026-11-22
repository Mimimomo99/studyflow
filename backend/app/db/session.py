from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url


def build_engine(url: str):
    database = make_url(url).database
    if not database or database == ":memory:":
        raise ValueError("Use a file database (tests use temporary files)")
    Path(database).resolve().parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 5})

    @event.listens_for(engine, "connect")
    def configure(connection, _):
        connection.isolation_level = None
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    @event.listens_for(engine, "begin")
    def begin(connection):
        # Serialize short local transactions, including read-modify-write transitions.
        # Never hold this transaction while making external network calls.
        connection.exec_driver_sql("BEGIN IMMEDIATE")

    return engine
