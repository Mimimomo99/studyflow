#!/usr/bin/env sh
set -eu
TASK_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ -x "$TASK_ROOT/.venv/bin/python" ]; then
    TASK_PYTHON="$TASK_ROOT/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
    TASK_PYTHON=python3
elif command -v python >/dev/null 2>&1; then
    TASK_PYTHON=python
else
    echo 'Please install Python 3.12+ from https://www.python.org/downloads/' >&2
    exit 1
fi
exec "$TASK_PYTHON" "$TASK_ROOT/scripts/manage.py" start "$@"
