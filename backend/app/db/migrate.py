from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy.orm import Session

from app.models import User

BACKEND = Path(__file__).resolve().parents[2]


def migrate(engine):
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


def initialize(engine, timezone):
    migrate(engine)
    with Session(engine) as db, db.begin():
        if db.get(User, 1) is None:
            db.add(User(id=1, timezone=timezone))
