"""Check Git's publication candidate without printing potential secret values."""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY_PATTERNS = [
    re.compile(rb"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{32,}"),
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb"\b(?:ghp_|github_pat_)[A-Za-z0-9_]{30,}"),
]
PRIVATE_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".pem", ".key", ".p12", ".pfx", ".log"}


def candidate_paths():
    output = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT
    )
    return sorted(set(output.decode("utf-8").split("\0")) - {""})


def issues_for(path, content=None):
    name = Path(path)
    parts = name.parts
    if (
        name.name.startswith(".env")
        and name.name != ".env.example"
        or name.suffix.lower() in PRIVATE_SUFFIXES
        or name.name.endswith((".db-wal", ".db-shm"))
        or any(part in {".venv", "node_modules", "__pycache__"} for part in parts)
        or parts[0] == "data"
        and path != "data/.gitkeep"
        or path.startswith("frontend/dist/")
    ):
        return ["不应发布的本地数据或构建文件"]
    file = ROOT / name
    if content is None and not file.is_file():
        return []
    content = file.read_bytes() if content is None else content
    return (
        ["检测到疑似密钥，请在本机检查内容"]
        if any(pattern.search(content) for pattern in KEY_PATTERNS)
        else []
    )


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    failed = False
    try:
        paths = candidate_paths()
        for path in paths:
            for issue in issues_for(path):
                print(f"FAIL: {path}: {issue}")
                failed = True
            indexed = subprocess.run(
                ["git", "show", f":{path}"],
                cwd=ROOT,
                check=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            if indexed.returncode == 0:
                for issue in issues_for(path, indexed.stdout):
                    print(f"FAIL: 暂存区 {path}: {issue}")
                    failed = True
        required = [
            ".env",
            "data/studyflow.db",
            "data/backups/local.db",
            ".venv/local",
            "frontend/node_modules/local",
            "frontend/dist/index.html",
        ]
        for path in required:
            ignored = subprocess.run(
                ["git", "check-ignore", "--no-index", "-q", path], cwd=ROOT, check=False
            )
            if ignored.returncode != 0:
                print(f"FAIL: .gitignore 未排除 {path}")
                failed = True
        if not failed:
            print(f"PASS: {len(paths)} 个待发布文件已检查，常见密钥与个人数据未发现。")
        return 1 if failed else 0
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"发布检查失败：{error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
