# 数据库设计

数据库默认位于 `data/studyflow.db`，由 Alembic revision `0001` 创建。共 10 张业务表，另有 Alembic 版本表。模型的完整字段和约束见 `backend/app/models/__init__.py`，迁移文件保存独立的建表快照。

| 表 | 主要内容 | 关键约束 / 索引 |
|---|---|---|
| users | 时区、专注与休息时长、主题、旧偏好元数据 | 主键；默认本地用户为 1 |
| tasks | 目标、阶段、任务、优先级、顺序、完成状态、来源 | 父任务外键；用户与来源键唯一；父级索引 |
| daily_plans | 日期、标题和预计时长快照、完成及取消时间 | 用户＋任务＋日期唯一；每任务一个活动计划 |
| focus_sessions | 任务、可选计划、目标时长、状态及起止时间 | 每用户一个 running/paused 会话；任务时间索引 |
| focus_intervals | 实际专注的连续区间 | 每会话一个未关闭区间；结束时间不能早于开始 |
| vocabulary_cards | 词义、例句、容易度、间隔、到期时间、版本 | 用户＋规范化单词唯一；到期索引 |
| review_logs | 评分、作答、耗时、可选专注关联、调度前后状态 | 评分范围 0～5；卡片时间索引 |
| agent_runs | 智能辅助输入快照、结果、模型、提示词版本、错误码 | 用户外键；output JSON 保存内容及用量元数据 |
| idempotency_records | 操作、请求键、内容哈希和成功响应 | 用户＋操作＋请求键唯一 |
| legacy_daily_stats | 旧 Pomodoro 的每日绝对汇总 | 用户＋来源＋日期唯一 |

```mermaid
erDiagram
    users ||--o{ tasks : owns
    tasks o|--o{ tasks : contains
    tasks ||--o{ daily_plans : schedules
    tasks ||--o{ focus_sessions : executes
    daily_plans o|--o{ focus_sessions : links
    focus_sessions ||--o{ focus_intervals : records
    users ||--o{ vocabulary_cards : learns
    vocabulary_cards ||--o{ review_logs : reviews
    focus_sessions o|--o{ review_logs : links
    users ||--o{ agent_runs : requests
    users ||--o{ idempotency_records : deduplicates
    users ||--o{ legacy_daily_stats : imports
```

外键不级联删除学习历史，接口使用归档。计时总时长和效率报表由明细派生，避免同时维护多份累计值。旧汇总缺少明细，因此单独保存并在报表明确标注来源。

## 修改表结构

从 `backend` 目录执行：

```powershell
& ..\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "describe_change"
& ..\.venv\Scripts\python.exe -m alembic upgrade head
& ..\.venv\Scripts\python.exe -m alembic check
```

审阅自动生成的迁移，尤其是数据转换。应用启动也会执行 `upgrade head`。当前应用请求事务较短且串行，第三阶段模型调用必须在事务外运行。

需要复制数据库备份时，先停止后端，或使用 SQLite 在线 backup API；运行中的 WAL 数据库不能只复制主 `.db` 文件。
