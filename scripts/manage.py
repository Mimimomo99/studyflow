"""Cross-platform installation, local service management and SQLite backup."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
VENV = ROOT / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
INSTANCE = hashlib.sha256(str(ROOT).encode("utf-8")).hexdigest()[:16]
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class SetupError(RuntimeError):
    pass


def announce(text):
    print(f"[StudyFlow] {text}", flush=True)


def run(args, cwd=ROOT, capture=False):
    return subprocess.run(
        [str(arg) for arg in args],
        cwd=cwd,
        check=True,
        env={**os.environ, "PYTHONUTF8": "1"},
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE if capture else None,
    ).stdout


def digest(paths):
    result = hashlib.sha256()
    for path in sorted(paths):
        if path.is_file():
            result.update(path.relative_to(ROOT).as_posix().encode())
            result.update(b"\0")
            result.update(path.read_bytes())
    return result.hexdigest()


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def stamp(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def package_manager():
    node = shutil.which("node")
    if not node:
        raise SetupError("请先安装 Node.js 24，再重新运行启动脚本：https://nodejs.org/")
    major = int(run([node, "--version"], capture=True).strip().lstrip("v").split(".")[0])
    if major < 24:
        raise SetupError("当前 Node.js 版本过低，请安装 Node.js 24 或更新版本。")
    version = json.loads((FRONTEND / "package.json").read_text(encoding="utf-8"))[
        "packageManager"
    ].split("@")[-1]
    pnpm = shutil.which("pnpm")
    if pnpm:
        try:
            if run([pnpm, "--version"], capture=True).strip() == version:
                return [pnpm]
        except (OSError, subprocess.CalledProcessError):
            pass
    npx = shutil.which("npx")
    if npx:
        return [npx, "--yes", f"pnpm@{version}"]
    raise SetupError(f"请安装 pnpm {version}（npm install --global pnpm@{version}），再重试。")


@contextmanager
def setup_lock():
    lock = ROOT / "data/run/setup.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a+b") as handle:
        if lock.stat().st_size == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise SetupError("另一个安装或启动过程正在准备环境，请稍后重试。") from exc
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def setup(force=False):
    with setup_lock():
        prepare(force)


def prepare(force=False):
    if sys.version_info < (3, 12):
        raise SetupError("需要 Python 3.12 或更新版本：https://www.python.org/downloads/")
    if not PYTHON.is_file():
        announce("正在创建独立 Python 环境…")
        run([sys.executable, "-m", "venv", VENV])
    dependency_hash = digest([BACKEND / "requirements-lock.txt"])
    marker = VENV / ".studyflow-dependencies.json"
    if force or read_json(marker).get("hash") != dependency_hash:
        announce("正在按锁定版本安装后端依赖…")
        run(
            [
                PYTHON,
                "-m",
                "pip",
                "--disable-pip-version-check",
                "install",
                "-r",
                BACKEND / "requirements-lock.txt",
            ]
        )
        stamp(marker, {"hash": dependency_hash})
    run(
        [
            PYTHON,
            "-c",
            "import fastapi, sqlalchemy, alembic, openai; assert __import__('sys').version_info >= (3, 12)",
        ]
    )
    if not (ROOT / ".env").exists():
        shutil.copyfile(ROOT / ".env.example", ROOT / ".env")
        announce("已创建 .env；智能功能可稍后填写 Key，基础功能可直接使用。")
    inputs = [
        FRONTEND / name
        for name in [
            "package.json",
            "pnpm-lock.yaml",
            "index.html",
            "tsconfig.json",
            "vite.config.ts",
        ]
    ]
    inputs += [
        path
        for folder in ["src", "public"]
        for path in (FRONTEND / folder).rglob("*")
        if path.is_file()
    ]
    build_hash = digest(inputs)
    build_stamp = FRONTEND / "dist" / ".studyflow-build.json"
    if (
        force
        or not (FRONTEND / "dist/index.html").is_file()
        or read_json(build_stamp).get("hash") != build_hash
    ):
        pm = package_manager()
        announce("正在安装前端依赖并构建中文页面…")
        run([*pm, "install", "--frozen-lockfile"], cwd=FRONTEND)
        run([*pm, "run", "build"], cwd=FRONTEND)
        stamp(build_stamp, {"hash": build_hash})
    announce("正在检查本地数据库结构…")
    run([PYTHON, "-m", "app.cli", "init"], cwd=BACKEND)
    announce("环境已就绪。已有 .env 和学习记录均已保留。")


def health(port):
    try:
        with HTTP.open(f"http://127.0.0.1:{port}/health", timeout=1) as response:
            result = json.load(response)
        return result if isinstance(result, dict) else {}
    except (OSError, ValueError, urllib.error.URLError):
        return {}


def listening(port):
    with socket.socket() as connection:
        connection.settimeout(0.3)
        return connection.connect_ex(("127.0.0.1", port)) == 0


def own_service(state):
    return (
        state.get("service") == "studyflow"
        and state.get("status") == "ok"
        and state.get("instance") == INSTANCE
    )


def record_path(port):
    return ROOT / "data" / "run" / f"server-{port}.json"


def start(port, no_browser=False, force=False):
    setup(force)
    state = health(port)
    if not own_service(state):
        if listening(port):
            raise SetupError(
                f"端口 {port} 已被其他服务或旧版进程使用。请先关闭它，或使用 --port 8001。"
            )
        logs = ROOT / "data/logs"
        logs.mkdir(parents=True, exist_ok=True)
        tag = datetime.now().strftime("%Y%m%d-%H%M%S")
        out_path, err_path = logs / f"{tag}-{port}.out.log", logs / f"{tag}-{port}.err.log"
        options = (
            {"creationflags": subprocess.CREATE_NO_WINDOW}
            if os.name == "nt"
            else {"start_new_session": True}
        )
        with out_path.open("ab") as output, err_path.open("ab") as errors:
            process = subprocess.Popen(
                [
                    str(PYTHON),
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                ],
                cwd=BACKEND,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=errors,
                env={**os.environ, "PYTHONUTF8": "1"},
                **options,
            )
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            state = health(port)
            if own_service(state):
                stamp(record_path(port), {"pid": state["pid"], "instance": INSTANCE, "port": port})
                break
            if process.poll() is not None:
                raise SetupError(f"服务启动失败，请查看日志：{err_path}")
            time.sleep(0.2)
        else:
            raise SetupError(f"服务启动超时，请查看日志：{err_path}")
    url = f"http://127.0.0.1:{port}/"
    announce(f"中文工作台已启动：{url}")
    announce("日志：data/logs/；停止服务：运行 stop.bat 或 python scripts/manage.py stop。")
    if not no_browser:
        webbrowser.open(url)


def stop(port):
    record, state = read_json(record_path(port)), health(port)
    if not listening(port):
        announce("服务已停止。")
        return
    if (
        not own_service(state)
        or record.get("instance") != INSTANCE
        or record.get("pid") != state.get("pid")
    ):
        raise SetupError("无法确认进程由本项目启动，未关闭任何程序。请检查端口或原启动窗口。")
    os.kill(record["pid"], signal.SIGTERM)
    deadline = time.monotonic() + 8
    while listening(port) and time.monotonic() < deadline:
        time.sleep(0.1)
    if listening(port):
        raise SetupError("服务仍未退出，请查看日志后手动检查进程。")
    record_path(port).unlink(missing_ok=True)
    announce("本项目服务已停止，学习数据已保留。")


def backup_sqlite(database, destination):
    database, destination = Path(database).resolve(), Path(destination).resolve()
    if not database.is_file():
        raise SetupError("还没有可备份的数据库，请先启动应用。")
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation prevents accidentally overwriting either a backup or source database.
    with destination.open("xb"):
        pass
    try:
        with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as source:
            with sqlite3.connect(destination) as target:
                source.backup(target)
                if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise SetupError("备份未通过完整性检查。")
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    return destination


def backup(output=None):
    if not PYTHON.is_file():
        raise SetupError("请先运行 setup，创建项目环境。")
    path = run(
        [
            PYTHON,
            "-c",
            "from app.core.config import Settings; from sqlalchemy.engine import make_url; print(make_url(Settings().database_url).database)",
        ],
        cwd=BACKEND,
        capture=True,
    ).strip()
    destination = (
        output or ROOT / "data/backups" / f"studyflow-{datetime.now():%Y%m%d-%H%M%S-%f}.db"
    )
    announce(f"数据库已安全备份：{backup_sqlite(path, destination)}")
    announce("备份只含学习数据库；API Key 仍保存在原来的 .env。")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="StudyFlow 本地安装、启动、停止、状态与数据备份")
    parser.add_argument("command", choices=["setup", "start", "stop", "status", "backup"])
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--force", action="store_true", help="重新安装依赖并构建页面")
    parser.add_argument("--output", type=Path, help="备份目标文件，必须尚不存在")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("端口需要在 1024～65535 之间。")
    try:
        if args.command == "setup":
            setup(args.force)
        elif args.command == "start":
            start(args.port, args.no_browser, args.force)
        elif args.command == "stop":
            stop(args.port)
        elif args.command == "backup":
            backup(args.output)
        else:
            state = health(args.port)
            announce(
                f"服务正常：http://127.0.0.1:{args.port}/"
                if own_service(state)
                else "本项目服务尚未运行。"
            )
            return 0 if own_service(state) else 1
        return 0
    except (SetupError, OSError, ValueError, subprocess.CalledProcessError, sqlite3.Error) as error:
        announce(f"操作未完成：{error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
