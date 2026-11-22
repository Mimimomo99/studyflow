"""Local database initialization and read-only-source legacy import."""

import argparse
import json
import time
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import DomainError
from app.db.migrate import initialize
from app.db.session import build_engine
from app.schemas import PomodoroBackup, ShiguangBackup
from app.services import imports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "import-shiguang", "import-pomodoro"])
    parser.add_argument("file", nargs="?", type=Path)
    args = parser.parse_args()
    if args.command != "init" and args.file is None:
        parser.error("Import requires a JSON file")
    settings = Settings()
    engine = build_engine(settings.database_url)
    try:
        # Validate input before modifying the database. Never write to the source file.
        if args.command != "init":
            content = json.loads(args.file.read_text(encoding="utf-8-sig"))
            schema = ShiguangBackup if args.command == "import-shiguang" else PomodoroBackup
            backup = schema.model_validate(content)
        initialize(engine, settings.timezone)
        if args.command == "init":
            result = {"status": "initialized", "database": settings.database_url}
        else:
            with Session(engine) as db, db.begin():
                importer = (
                    imports.shiguang if args.command == "import-shiguang" else imports.pomodoro
                )
                result = importer(db, backup, time.time_ns() // 1_000_000)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, ValidationError, DomainError, SQLAlchemyError) as exc:
        parser.exit(1, f"Import/initialization failed: {exc}\n")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
