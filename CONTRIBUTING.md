# 参与开发

先阅读 [README](README.md)、[架构规则](docs/architecture.md) 与 [API 文档](docs/api.md)。使用 Python 3.12+、Node.js 24+；安装依赖可执行 `python scripts/manage.py setup`。

## 提交前

在项目根目录执行（Windows 将 `.venv/bin/python` 换成 `.venv/Scripts/python.exe`）：

```sh
.venv/bin/python -m ruff check backend scripts
.venv/bin/python -m ruff format --check backend scripts
cd backend
../.venv/bin/python -m pytest -q
../.venv/bin/python -m alembic check
cd ../frontend
pnpm run build
pnpm run format:check
cd ..
.venv/bin/python scripts/check_release.py
```

自动测试使用临时数据库和模拟模型，日常检查不会产生模型费用。真实模型验证仅在明确需要时执行 `scripts/verify-live-ai.py`，详见 [智能功能说明](docs/ai.md)。

功能改动应说明问题、结果与验证；涉及计划完成率、跨日计时、复习调度或旧数据迁移时，补充能复现业务边界的测试。数据库结构变更通过 Alembic 迁移完成。

不要提交 `.env`、数据库、备份、日志和个人学习记录。发布检查只覆盖常见敏感内容模式，提交前仍应阅读 `git diff --cached`。
